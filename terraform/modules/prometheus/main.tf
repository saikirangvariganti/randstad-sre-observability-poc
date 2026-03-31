# Prometheus infrastructure module
# Provisions Prometheus server, AlertManager, and node-exporters

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "production"
}

variable "prometheus_instance_type" {
  description = "EC2 instance type for Prometheus"
  type        = string
  default     = "t3.xlarge"
}

variable "retention_days" {
  description = "Prometheus data retention in days"
  type        = number
  default     = 15
}

variable "vpc_id" {
  description = "VPC ID for Prometheus deployment"
  type        = string
}

variable "subnet_ids" {
  description = "Subnet IDs for Prometheus instances"
  type        = list(string)
}

variable "storage_size_gb" {
  description = "EBS volume size for Prometheus data"
  type        = number
  default     = 500
}

resource "aws_instance" "prometheus" {
  ami           = data.aws_ami.amazon_linux.id
  instance_type = var.prometheus_instance_type
  subnet_id     = var.subnet_ids[0]

  vpc_security_group_ids = [aws_security_group.prometheus.id]

  root_block_device {
    volume_size = 50
    volume_type = "gp3"
  }

  tags = {
    Name        = "prometheus-${var.environment}"
    Environment = var.environment
    Role        = "monitoring"
    ManagedBy   = "terraform"
  }
}

resource "aws_ebs_volume" "prometheus_data" {
  availability_zone = aws_instance.prometheus.availability_zone
  size              = var.storage_size_gb
  type              = "gp3"
  iops              = 3000
  throughput        = 125

  tags = {
    Name        = "prometheus-data-${var.environment}"
    Environment = var.environment
  }
}

resource "aws_volume_attachment" "prometheus_data" {
  device_name = "/dev/xvdf"
  volume_id   = aws_ebs_volume.prometheus_data.id
  instance_id = aws_instance.prometheus.id
}

resource "aws_security_group" "prometheus" {
  name_prefix = "prometheus-${var.environment}-"
  vpc_id      = var.vpc_id

  ingress {
    description = "Prometheus UI/API"
    from_port   = 9090
    to_port     = 9090
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }

  ingress {
    description = "AlertManager"
    from_port   = 9093
    to_port     = 9093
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
    Name        = "prometheus-sg-${var.environment}"
    Environment = var.environment
  }
}

data "aws_ami" "amazon_linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["amzn2-ami-hvm-*-x86_64-gp2"]
  }
}

output "prometheus_instance_id" {
  value = aws_instance.prometheus.id
}

output "prometheus_private_ip" {
  value = aws_instance.prometheus.private_ip
}

output "prometheus_security_group_id" {
  value = aws_security_group.prometheus.id
}
