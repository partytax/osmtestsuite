locals {
  manage_dns = var.dns_domain != "" && var.dns_record_name != "" && var.load_balancer_ip != ""

  admin_ports = {
    ssh            = 22
    kubernetes-api = 6443
  }
  internal_tcp_ports = {
    etcd           = "2379-2381"
    kubernetes-api = "6443"
    kubelet        = "10250"
  }
  load_balancer_ports = {
    http  = var.http_node_port
    https = var.https_node_port
  }

  ingress_rules = merge(
    { for name, port in local.admin_ports : "admin-${name}" => {
      protocol   = "tcp"
      port_range = tostring(port)
      cidr       = [var.admin_cidr]
    } },
    { for name, ports in local.internal_tcp_ports : "cluster-${name}" => {
      protocol   = "tcp"
      port_range = ports
      cidr       = [civo_network.this.cidr_v4]
    } },
    { "cluster-flannel-vxlan" = {
      protocol   = "udp"
      port_range = "8472"
      cidr       = [civo_network.this.cidr_v4]
    } },
    { for name, port in local.load_balancer_ports : "load-balancer-${name}" => {
      protocol   = "tcp"
      port_range = tostring(port)
      cidr       = var.load_balancer_cidrs
    } }
  )
}

resource "civo_network" "this" {
  label = var.cluster_name
}

resource "civo_firewall" "this" {
  name                 = "${var.cluster_name}-k3s"
  network_id           = civo_network.this.id
  create_default_rules = false

  dynamic "ingress_rule" {
    for_each = local.ingress_rules
    iterator = rule

    content {
      label      = rule.key
      protocol   = rule.value.protocol
      port_range = rule.value.port_range
      cidr       = rule.value.cidr
      action     = "allow"
    }
  }
}

resource "civo_kubernetes_cluster" "this" {
  name         = var.cluster_name
  applications = "cert-manager"
  network_id   = civo_network.this.id
  firewall_id  = civo_firewall.this.id

  pools {
    label      = "default"
    size       = var.node_size
    node_count = var.node_count
  }
}

data "civo_dns_domain_name" "this" {
  count = local.manage_dns ? 1 : 0
  name  = var.dns_domain
}

resource "civo_dns_domain_record" "this" {
  count = local.manage_dns ? 1 : 0

  domain_id = data.civo_dns_domain_name.this[0].id
  type      = "A"
  name      = var.dns_record_name
  value     = var.load_balancer_ip
  ttl       = 600
}
