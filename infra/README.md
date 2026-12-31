# Deployment and infrastructure

The split is deliberate: Terraform creates Civo infrastructure; Helm manages Kubernetes workloads. Civo's cloud controller manager creates the load balancer when the Traefik `Service` gets type `LoadBalancer`. Terraform never owns that load balancer.

## Order of operations

1. Create `infra/terraform.tfvars` from `terraform.tfvars.example`. Both CIDR inputs are required. Use a real admin/bastion address and the Civo load-balancer source range, not documentation addresses.
2. Authenticate and create the cluster:

   ```sh
   export CIVO_TOKEN='...'
   cd infra
   terraform init
   terraform plan
   terraform apply
   terraform output -raw kubeconfig
   ```

   The cluster excludes marketplace Traefik and cert-manager; the pipeline installs cert-manager with Helm. The configuration uses the default K3s/flannel network. It allows SSH and API access only from `admin_cidr`, cluster traffic only from the VPC, and public ingress only from `load_balancer_cidrs` to TCP 30080 and 30443. Other inbound ports, including the rest of the NodePort range, stay closed.

3. Configure all of these repository Actions secrets:

   | Secret | Purpose |
   | --- | --- |
   | `KUBECONFIG` | Full kubeconfig from `terraform output -raw kubeconfig`; grants the workflow access to the Civo cluster |
   | `ADMIN_USERNAME` | Initial application administrator |
   | `ADMIN_PASSWORD` | Initial administrator password |
   | `SESSION_SECRET` | Long, random cookie-signing key |
   | `APP_HOSTNAME` | DNS name such as `osmtest.example.com` |
   | `LETSENCRYPT_EMAIL` | ACME account contact |

   GitHub supplies `GITHUB_TOKEN` automatically for publishing to GHCR; do not create an Actions secret for it.

4. Run `.github/workflows/deploy.yml`. It builds and pushes GHCR images, installs the standard-channel Gateway API CRDs idempotently, installs Traefik and cert-manager from their official charts, then installs the platform and app charts. The pinned cert-manager chart installs both its controller and CRDs. Kubernetes pulls the public image anonymously, without a pull secret.

   After the first publish, open the GHCR package's settings and set its visibility to **Public**. If the first deployment could not pull the image, rerun the workflow after changing visibility. A public repository does not automatically make its package public.
5. Wait for the Traefik Service's external IP. To let Terraform create the DNS record, set `load_balancer_ip`, `dns_domain`, and `dns_record_name` and run `terraform apply` again. The zone must already exist in Civo DNS. Leave any of the IP/domain inputs empty to manage DNS elsewhere.

For a manual app install, provide equivalent values rather than putting passwords on a command line:

```sh
helm upgrade --install osmtest-platform charts/platform \
  --namespace osmtest --create-namespace \
  --set-string gateway.hostname=osmtest.example.com \
  --set-string issuer.email=admin@example.com
helm upgrade --install osmtest charts/osmtest \
  --namespace osmtest --values secure-values.yaml --wait
```

`secure-values.yaml` is local-only and supplies `admin.password`, `sessionSecret`, and `httpRoute.host`. The app chart also accepts `admin.username` (default `admin`), image settings, and an optional existing claim.

## Assumptions and limits

- Terraform state is local in `infra/terraform.tfstate`; `infra/.gitignore` excludes state and tfvars. Back up the state and do not run concurrent applies. Moving to a remote, locked backend is a separate change.
- Confirm Civo's load-balancer source addresses before production. Some load balancers preserve client source IPs; in that mode an LB-CIDR-only NodePort rule will not pass traffic. Do not silently replace it with `0.0.0.0/0`.
- Traefik's Service maps external ports 80/443 to container entrypoints 8000/8443. Gateway listeners must use 8000/8443; the firewall still allows the external NodePorts 30080/30443. Changing those NodePorts requires matching Terraform changes. Egress uses Civo's normal firewall behavior. Changing CNI or K3s networking requires reviewing the internal rules.
- The shared Gateway and app HTTPRoute are installed in `osmtest`. Gateway listeners accept routes from the same namespace. A route in another namespace needs an explicit `ReferenceGrant` and a broader `allowedRoutes` policy.
- The pipeline pins cert-manager's official OCI chart to v1.16.2, installs its controller and CRDs together, and enables Gateway API support for certificate annotations and the `gatewayHTTPRoute` HTTP-01 solver. DNS must point to the load balancer and TCP 80 must be reachable for issuance. The Gateway has one HTTPS hostname/certificate; add listeners and certificates when adding hostnames.
- Traefik's container image is fixed to v3.8.3 and the official chart to 43.4.0. Update both together and render the chart after upgrades because its values schema can change between major chart versions.
- One replica, `Recreate`, and a ReadWriteOnce PVC protect SQLite from concurrent writers. This is not high availability, and no backup/restore system is included.
- Helm stores release values in the cluster. Use the workflow's generated values file or a protected local values file, restrict cluster access, and rotate credentials if a release or state file is exposed.
