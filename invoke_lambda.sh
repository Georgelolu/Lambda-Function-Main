#!/bin/bash
aws lambda invoke \
  --function-name create-ec2-instance \
  --payload '{"ssh_cidr":"203.0.113.4/32","key_name":"my-lambda-key","s3_bucket":"my-ec2-keys","kms_key_id":"arn:aws:kms:..."}' \
  output.json

cat output.json
