# Kafka (MSK) infrastructure module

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

variable "broker_instance_type" {
  type    = string
  default = "kafka.m5.large"
}

variable "broker_count" {
  type    = number
  default = 3
}

variable "ebs_volume_size" {
  type    = number
  default = 500
}

resource "aws_msk_cluster" "observability" {
  cluster_name           = "observability-${var.environment}"
  kafka_version          = "3.5.1"
  number_of_broker_nodes = var.broker_count

  broker_node_group_info {
    instance_type = var.broker_instance_type
    client_subnets = var.subnet_ids
    storage_info {
      ebs_storage_info {
        volume_size = var.ebs_volume_size
      }
    }
    security_groups = [aws_security_group.kafka.id]
  }

  encryption_info {
    encryption_in_transit {
      client_broker = "TLS"
      in_cluster    = true
    }
  }

  configuration_info {
    arn      = aws_msk_configuration.observability.arn
    revision = aws_msk_configuration.observability.latest_revision
  }

  tags = {
    Name        = "observability-kafka-${var.environment}"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_msk_configuration" "observability" {
  name              = "observability-config-${var.environment}"
  kafka_versions    = ["3.5.1"]

  server_properties = <<PROPERTIES
auto.create.topics.enable=false
num.partitions=6
default.replication.factor=3
min.insync.replicas=2
log.retention.hours=168
log.retention.bytes=536870912000
PROPERTIES
}

resource "aws_security_group" "kafka" {
  name_prefix = "kafka-${var.environment}-"
  vpc_id      = var.vpc_id

  ingress {
    description = "Kafka plaintext"
    from_port   = 9092
    to_port     = 9092
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }

  ingress {
    description = "Kafka TLS"
    from_port   = 9094
    to_port     = 9094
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
    Name = "kafka-sg-${var.environment}"
  }
}

output "kafka_bootstrap_brokers" {
  value = aws_msk_cluster.observability.bootstrap_brokers_tls
}

output "kafka_cluster_arn" {
  value = aws_msk_cluster.observability.arn
}
