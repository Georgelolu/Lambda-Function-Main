import os
import json
import boto3
import time
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ec2 = boto3.client('ec2')
s3 = boto3.client('s3') if os.environ.get('S3_BUCKET') else None
kms = boto3.client('kms') if os.environ.get('KMS_KEY_ID') else None

# Environment variables (set these when creating the Lambda)
AMI_ID = os.environ.get('AMI_ID')            # e.g., "ami-0abcdef1234567890" (required)
INSTANCE_TYPE = os.environ.get('INSTANCE_TYPE', 't3.micro')
KEY_PAIR_NAME = os.environ.get('KEY_PAIR_NAME')  # optional: provide an existing key pair name
S3_BUCKET = os.environ.get('S3_BUCKET')      # optional: bucket to store new private key
KMS_KEY_ID = os.environ.get('KMS_KEY_ID')    # optional: KMS key for server-side encryption
SECURITY_GROUP_NAME = os.environ.get('SECURITY_GROUP_NAME', 'lambda-ssh-sg')
SSH_CIDR = os.environ.get('SSH_CIDR', '0.0.0.0/0')  # strongly recommend to set your IP like 203.0.113.4/32


def get_default_vpc_id():
    resp = ec2.describe_vpcs(Filters=[{'Name': 'isDefault', 'Values': ['true']}])
    vpcs = resp.get('Vpcs', [])
    if vpcs:
        return vpcs[0]['VpcId']
    # fallback to first VPC
    resp = ec2.describe_vpcs()
    return resp['Vpcs'][0]['VpcId']


def ensure_security_group(vpc_id, sg_name, ssh_cidr):
    # Try to find existing SG
    resp = ec2.describe_security_groups(Filters=[
        {'Name': 'group-name', 'Values': [sg_name]},
        {'Name': 'vpc-id', 'Values': [vpc_id]}
    ])
    if resp['SecurityGroups']:
        sg = resp['SecurityGroups'][0]
        sg_id = sg['GroupId']
        logger.info(f"Found existing SG {sg_id}")
    else:
        # create
        resp = ec2.create_security_group(
            Description='Security group that allows SSH from specified CIDR',
            GroupName=sg_name,
            VpcId=vpc_id
        )
        sg_id = resp['GroupId']
        logger.info(f"Created SG {sg_id}")
        # add SSH rule
        ec2.authorize_security_group_ingress(
            GroupId=sg_id,
            IpPermissions=[{
                'IpProtocol': 'tcp',
                'FromPort': 22,
                'ToPort': 22,
                'IpRanges': [{'CidrIp': ssh_cidr, 'Description': 'SSH access'}]
            }]
        )
    return sg_id


def create_key_pair(name):
    resp = ec2.create_key_pair(KeyName=name)
    private_key = resp['KeyMaterial']
    return private_key


def upload_key_to_s3(bucket, key_name, private_key, kms_key_id=None):
    extra_args = {}
    if kms_key_id:
        extra_args['ServerSideEncryption'] = 'aws:kms'
        extra_args['SSEKMSKeyId'] = kms_key_id
    s3.put_object(Bucket=bucket, Key=key_name, Body=private_key.encode('utf-8'), **extra_args)
    return f"s3://{bucket}/{key_name}"


def lambda_handler(event, context):
    # event can include optional overrides
    ssh_cidr = event.get('ssh_cidr', SSH_CIDR)
    key_name = event.get('key_name', KEY_PAIR_NAME or f"lambda-key-{int(time.time())}")
    ami_id = event.get('ami_id', AMI_ID)
    instance_type = event.get('instance_type', INSTANCE_TYPE)
    s3_bucket = event.get('s3_bucket', S3_BUCKET)
    kms_key_id = event.get('kms_key_id', KMS_KEY_ID)

    if not ami_id:
        raise Exception("AMI_ID must be set either via environment variable or event")

    vpc_id = get_default_vpc_id()
    logger.info(f"Using VPC {vpc_id}")

    sg_id = ensure_security_group(vpc_id, SECURITY_GROUP_NAME, ssh_cidr)
    logger.info(f"Using Security Group {sg_id}")

    # Key pair: if name exists, assume it exists in the account; otherwise create it.
    private_key_material = None
    s3_uri = None
    try:
        # check if key exists
        ec2.describe_key_pairs(KeyNames=[key_name])
        logger.info(f"Key pair {key_name} already exists - will reuse it (no private key available).")
    except ec2.exceptions.ClientError as e:
        if 'InvalidKeyPair.NotFound' in str(e):
            logger.info(f"Creating key pair {key_name}")
            private_key_material = create_key_pair(key_name)
            if s3_bucket:
                s3_key = f"ec2-keys/{key_name}.pem"
                s3_uri = upload_key_to_s3(s3_bucket, s3_key, private_key_material, kms_key_id)
                logger.info(f"Uploaded private key to {s3_uri}")
            else:
                logger.info("No S3_BUCKET configured; private key will be returned in the Lambda response once.")
        else:
            raise

    # Launch EC2 instance
    resp = ec2.run_instances(
        ImageId=ami_id,
        InstanceType=instance_type,
        KeyName=key_name,
        MinCount=1,
        MaxCount=1,
        SecurityGroupIds=[sg_id],
        TagSpecifications=[{
            'ResourceType': 'instance',
            'Tags': [{'Key': 'CreatedBy', 'Value': 'lambda-create-ec2'},
                     {'Key': 'Name', 'Value': f"lambda-instance-{int(time.time())}"}]
        }]
    )
    instance = resp['Instances'][0]
    instance_id = instance['InstanceId']
    logger.info(f"Launched instance {instance_id}")

    # wait for public ip
    ec2_resource = boto3.resource('ec2')
    inst = ec2_resource.Instance(instance_id)
    inst.wait_until_running()
    inst.reload()
    public_ip = inst.public_ip_address

    result = {
        'InstanceId': instance_id,
        'PublicIp': public_ip,
        'KeyName': key_name,
        'SecurityGroupId': sg_id,
        'S3KeyUri': s3_uri if (s3_bucket and private_key_material) else None,
        'PrivateKey': private_key_material if (private_key_material and not s3_bucket) else None
    }
    logger.info("Instance ready: %s", result)
    return {
        'statusCode': 200,
        'body': json.dumps(result)
    }
