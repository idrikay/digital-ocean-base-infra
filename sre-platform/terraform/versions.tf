terraform {
  required_version = ">= 1.6.0"

  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.0"
    }
  }

  # Remote state in DigitalOcean Spaces (S3-compatible).
  # The bucket is supplied at init time so it never lives in the repo:
  #   terraform init -backend-config="bucket=<your-state-bucket>"
  # Credentials come from AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY (Spaces keys).
  backend "s3" {
    key    = "doks/terraform.tfstate"
    region = "us-east-1" # ignored by Spaces, required by the S3 backend

    endpoints = {
      s3 = "https://nyc3.digitaloceanspaces.com"
    }

    skip_credentials_validation = true
    skip_metadata_api_check     = true
    skip_requesting_account_id  = true
    skip_region_validation      = true
    skip_s3_checksum            = true
  }
}

provider "digitalocean" {
  token = var.do_token
}
