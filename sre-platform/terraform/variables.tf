variable "do_token" {
  description = "DigitalOcean API token (pass via TF_VAR_do_token)."
  type        = string
  sensitive   = true
}

variable "cluster_name" {
  description = "Name of the DOKS cluster."
  type        = string
  default     = "sre-platform"
}

variable "region" {
  description = "DigitalOcean region slug."
  type        = string
  default     = "nyc1"
}

variable "k8s_version_prefix" {
  description = "Kubernetes minor version to track, e.g. \"1.33.\". The latest DO patch release for this minor is selected."
  type        = string
  default     = "1.33."
}

variable "node_size" {
  description = "Droplet size for the worker pool."
  type        = string
  default     = "s-2vcpu-4gb"
}

variable "min_nodes" {
  description = "Minimum nodes in the autoscaling worker pool."
  type        = number
  default     = 1
}

variable "max_nodes" {
  description = "Maximum nodes in the autoscaling worker pool."
  type        = number
  default     = 2

  validation {
    condition     = var.max_nodes >= var.min_nodes
    error_message = "max_nodes must be greater than or equal to min_nodes."
  }
}

variable "tags" {
  description = "Tags applied to the cluster and node pool."
  type        = list(string)
  default     = ["sre-platform", "terraform"]
}
