# Grafana infrastructure module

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

variable "grafana_instance_type" {
  type    = string
  default = "t3.medium"
}

resource "aws_instance" "grafana" {
  ami           = data.aws_ami.amazon_linux.id
  instance_type = var.grafana_instance_type
  subnet_id     = var.subnet_ids[0]

  vpc_security_group_ids = [aws_security_group.grafana.id]

  tags = {
    Name        = "grafana-${var.environment}"
    Environment = var.environment
    Role        = "dashboards"
    ManagedBy   = "terraform"
  }
}

resource "aws_security_group" "grafana" {
  name_prefix = "grafana-${var.environment}-"
  vpc_id      = var.vpc_id

  ingress {
    description = "Grafana UI"
    from_port   = 3000
    to_port     = 3000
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
    Name = "grafana-sg-${var.environment}"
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

output "grafana_instance_id" {
  value = aws_instance.grafana.id
}

output "grafana_private_ip" {
  value = aws_instance.grafana.private_ip
}
