variable "region" {
  description = "Civo region."
  type        = string
  default     = "LON1"
}

variable "cluster_name" {
  description = "Name used for the cluster, network, and firewall."
  type        = string
  default     = "osmtest"
}

variable "node_size" {
  description = "Civo Kubernetes node size."
  type        = string
  default     = "g4s.kube.small"
}

variable "node_count" {
  description = "Number of cluster nodes."
  type        = number
  default     = 2

  validation {
    condition     = var.node_count >= 1
    error_message = "At least one node is required."
  }
}

variable "admin_cidr" {
  description = "Trusted admin/bastion CIDR allowed to reach SSH and the Kubernetes API."
  type        = string

  validation {
    condition     = can(cidrhost(var.admin_cidr, 0)) && !contains(["0.0.0.0/0", "::/0"], var.admin_cidr)
    error_message = "admin_cidr must be a valid, non-world-open CIDR, preferably a single IP such as 203.0.113.10/32."
  }
}

variable "load_balancer_cidrs" {
  description = "Civo load-balancer source CIDRs allowed to reach the two Traefik NodePorts."
  type        = list(string)

  validation {
    condition = (
      length(var.load_balancer_cidrs) > 0 &&
      alltrue([for cidr in var.load_balancer_cidrs : can(cidrhost(cidr, 0))]) &&
      !contains(var.load_balancer_cidrs, "0.0.0.0/0") &&
      !contains(var.load_balancer_cidrs, "::/0")
    )
    error_message = "Provide at least one valid load-balancer CIDR; world-open IPv4 and IPv6 ranges are forbidden."
  }
}

variable "http_node_port" {
  description = "Traefik HTTP NodePort; must match charts/platform/traefik-values.yaml."
  type        = number
  default     = 30080
}

variable "https_node_port" {
  description = "Traefik HTTPS NodePort; must match charts/platform/traefik-values.yaml."
  type        = number
  default     = 30443
}

variable "dns_domain" {
  description = "Existing Civo DNS zone. Empty disables DNS record management."
  type        = string
  default     = ""
}

variable "dns_record_name" {
  description = "Record name relative to dns_domain, for example osmtest."
  type        = string
  default     = "osmtest"
}

variable "load_balancer_ip" {
  description = "Public IP of the CCM-provisioned load balancer. Empty disables DNS record management."
  type        = string
  default     = ""
}
