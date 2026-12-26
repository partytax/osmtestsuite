output "cluster_id" {
  value = civo_kubernetes_cluster.this.id
}

output "cluster_name" {
  value = civo_kubernetes_cluster.this.name
}

output "network_cidr" {
  value = civo_network.this.cidr_v4
}

output "kubeconfig" {
  description = "Store this in the KUBECONFIG GitHub Actions secret; do not commit it."
  value       = civo_kubernetes_cluster.this.kubeconfig
  sensitive   = true
}

output "dns_record_id" {
  value = try(civo_dns_domain_record.this[0].id, null)
}
