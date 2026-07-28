# Lambda Create EC2

This repository contains files to deploy an AWS Lambda function (Python + boto3) that can create an EC2 instance, create or reuse an EC2 key pair, and create a security group allowing SSH from your IP.

Files added:
- lambda_ec2_policy.json — IAM policy for the Lambda execution role (least-privilege; replace placeholders)
- lambda-trust.json — Role trust policy for Lambda
- lambda_create_ec2.py — Python Lambda function that creates an EC2 instance
- package_and_deploy.sh — Helper script to package and deploy the Lambda
- aws_create_role.sh — Helper script to create IAM role and attach policy
- invoke_lambda.sh — Example invocation script

Important placeholders to replace before running scripts:
- ACCOUNT_ID
- REGION
- YOUR_S3_BUCKET / YOUR_KEY_BUCKET_NAME
- KMS key ARN or ID (if using KMS)
- AMI_ID (set it as an environment variable or replace in package script)
- SSH CIDR (set SSH_CIDR to your public IP/32)

Security notes:
- Restrict SSH access to a single IP (do not use 0.0.0.0/0)
- If the Lambda creates private key material, store it securely (S3 SSE-KMS or AWS Secrets Manager). Do not log keys to CloudWatch.
- Confirm the AMI you use returns a public IP and supports the SSH username (ec2-user, ubuntu, etc).

Usage overview:
1. Edit placeholders in scripts.
2. Create the IAM role: ./aws_create_role.sh
3. Package and deploy the Lambda: ./package_and_deploy.sh
4. Invoke the Lambda to create an EC2 instance: ./invoke_lambda.sh
5. Retrieve private key (from S3 or Lambda response), chmod 400, then ssh ec2-user@<PUBLIC_IP>

Cleanup:
- Terminate instances when finished
- Delete unused key pairs and S3 objects

