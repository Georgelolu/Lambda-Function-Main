#!/bin/bash
# Variables
ROLE_NAME=lambda-ec2-runner
POLICY_FILE=lambda_ec2_policy.json

# create role
aws iam create-role --role-name $ROLE_NAME --assume-role-policy-document file://lambda-trust.json || echo "Role may already exist"

# attach inline policy with the JSON from lambda_ec2_policy.json
aws iam put-role-policy --role-name $ROLE_NAME --policy-name LambdaEC2Policy --policy-document file://$POLICY_FILE || echo "Policy updated"

# attach basic managed execution policy for logs
aws iam attach-role-policy --role-name $ROLE_NAME --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole || echo "Managed policy attached"

# Print role ARN
aws iam get-role --role-name $ROLE_NAME --query 'Role.Arn' --output text
