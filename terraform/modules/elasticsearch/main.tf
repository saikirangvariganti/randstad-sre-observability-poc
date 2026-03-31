# Elasticsearch cluster infrastructure module

variable "environment" {
  type    = string
  default = "production"
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "domain_name" {
  type    = string
  default = "observability-logs"
}

variable "instance_type" {
  type    = string
  default = "r6g.large.elasticsearch"
}

variable "instance_count" {
  type    = number
  default = 3
}

variable "ebs_volume_size" {
  type    = number
  default = 500
}

resource "aws_elasticsearch_domain" "logs" {
  domain_name           = "${var.domain_name}-${var.environment}"
  elasticsearch_version = "7.10"

  cluster_config {
    instance_type          = var.instance_type
    instance_count         = var.instance_count
    zone_awareness_enabled = true

    zone_awareness_config {
      availability_zone_count = 2
    }

    warm_enabled = true
    warm_type    = "ultrawarm1.medium.elasticsearch"
    warm_count   = 2
  }

  ebs_options {
    ebs_enabled = true
    volume_size = var.ebs_volume_size
    volume_type = "gp3"
  }

  vpc_options {
    subnet_ids         = slice(var.subnet_ids, 0, 2)
    security_group_ids = [aws_security_group.elasticsearch.id]
  }

  encrypt_at_rest {
    enabled = true
  }

  node_to_node_encryption {
    enabled = true
  }

  tags = {
    Name        = "${var.domain_name}-${var.environment}"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_security_group" "elasticsearch" {
  name_prefix = "elasticsearch-${var.environment}-"
  vpc_id      = var.vpc_id

  ingress {
    description = "Elasticsearch HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "elasticsearch-sg-${var.environment}"
  }
}

output "elasticsearch_endpoint" {
  value = aws_elasticsearch_domain.logs.endpoint
}

output "elasticsearch_arn" {
  value = aws_elasticsearch_domain.logs.arn
}
