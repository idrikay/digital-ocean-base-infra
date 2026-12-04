# Resolve the newest DOKS patch release for the chosen minor version,
# so upgrades are an explicit change to var.k8s_version_prefix.
data "digitalocean_kubernetes_versions" "selected" {
  version_prefix = var.k8s_version_prefix
}

resource "digitalocean_kubernetes_cluster" "this" {
  name          = var.cluster_name
  region        = var.region
  version       = data.digitalocean_kubernetes_versions.selected.latest_version
  auto_upgrade  = true
  surge_upgrade = true
  tags          = var.tags

  maintenance_policy {
    day        = "sunday"
    start_time = "04:00"
  }

  node_pool {
    name       = "${var.cluster_name}-workers"
    size       = var.node_size
    auto_scale = true
    min_nodes  = var.min_nodes
    max_nodes  = var.max_nodes
    tags       = var.tags
  }

  lifecycle {
    # auto_upgrade moves the patch version outside Terraform.
    ignore_changes = [version]
  }
}
