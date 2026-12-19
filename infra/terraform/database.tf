resource "random_password" "db" {
  length  = 32
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = "${var.project_name}-db"
  subnet_ids = data.aws_subnets.default.ids
}

resource "aws_db_instance" "postgres" {
  identifier                   = "${var.project_name}-db"
  engine                       = "postgres"
  engine_version               = "16.4"
  instance_class               = var.db_instance_class
  allocated_storage            = var.db_allocated_storage
  max_allocated_storage        = var.db_allocated_storage * 3
  storage_type                 = "gp3"
  storage_encrypted            = true
  db_name                      = "cloudcost"
  username                     = "cloudcost"
  password                     = random_password.db.result
  db_subnet_group_name         = aws_db_subnet_group.main.name
  vpc_security_group_ids       = [aws_security_group.rds.id]
  publicly_accessible          = false
  multi_az                     = var.environment == "production"
  backup_retention_period      = 7
  deletion_protection          = var.enable_deletion_protection
  skip_final_snapshot          = !var.enable_deletion_protection
  performance_insights_enabled = true
  auto_minor_version_upgrade   = true
}

resource "aws_secretsmanager_secret" "database_url" {
  name                    = "${var.project_name}/database-url"
  description             = "SQLAlchemy URL for the cloud cost platform"
  recovery_window_in_days = 7
}

resource "aws_secretsmanager_secret_version" "database_url" {
  secret_id     = aws_secretsmanager_secret.database_url.id
  secret_string = "postgresql+psycopg2://cloudcost:${random_password.db.result}@${aws_db_instance.postgres.address}:5432/cloudcost"
}
