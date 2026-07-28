#!/bin/bash
# Zip the lambda_create_ec2.py and prepare for deployment
ZIP_FILE=lambda_create_ec2.zip
FUNC_NAME=create-ec2-instance
ROLE_ARN=arn:aws:iam::ACCOUNT_ID:role/lambda-ec2-runner
AMI_ID="AMI_ID_PLACEHOLDER"  # replace with correct AMI for your region

# package
zip -j "$ZIP_FILE" lambda_create_ec2.py

# create function (if it doesn't already exist)
aws lambda create-function \
  --function-name "$FUNC_NAME" \
  --runtime python3.10 \
  --handler lambda_create_ec2.lambda_handler \
  --zip-file fileb://"$ZIP_FILE" \
  --role "$ROLE_ARN" \
  --environment Variables="{AMI_ID=$AMI_ID,INSTANCE_TYPE=t3.micro,SECURITY_GROUP_NAME=lambda-ssh-sg,SSH_CIDR=YOUR_IP/32,S3_BUCKET=YOUR_S3_BUCKET, KMS_KEY_ID=YOUR_KMS_KEY_ID, KEY_PAIR_NAME=}" \
  --timeout 120 \
  --region YOUR_REGION || echo "If function exists, update code instead"

# If function already exists, update code:
aws lambda update-function-code --function-name "$FUNC_NAME" --zip-file fileb://"$ZIP_FILE" --region YOUR_REGION || true

# update configuration if needed
aws lambda update-function-configuration --function-name "$FUNC_NAME" --environment Variables="{AMI_ID=$AMI_ID,INSTANCE_TYPE=t3.micro,SECURITY_GROUP_NAME=lambda-ssh-sg,SSH_CIDR=YOUR_IP/32,S3_BUCKET=YOUR_S3_BUCKET, KMS_KEY_ID=YOUR_KMS_KEY_ID, KEY_PAIR_NAME=}" --region YOUR_REGION || true
