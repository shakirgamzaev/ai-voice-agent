import * as cdk from 'aws-cdk-lib/core';
import { Construct } from 'constructs';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as elbv2 from 'aws-cdk-lib/aws-elasticloadbalancingv2';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as ecr from 'aws-cdk-lib/aws-ecr';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import { SqsEventSource } from 'aws-cdk-lib/aws-lambda-event-sources';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as route53 from 'aws-cdk-lib/aws-route53';
import * as route53Targets from 'aws-cdk-lib/aws-route53-targets';
import * as elasticache from 'aws-cdk-lib/aws-elasticache';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as logs from 'aws-cdk-lib/aws-logs';

export class DevStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const vpc = new ec2.Vpc(this, 'Vpc', {
      vpcName: 'mira-test',
      ipAddresses: ec2.IpAddresses.cidr('10.0.0.0/16'),
      maxAzs: 2,
      natGateways: 1,
      subnetConfiguration: [
        { name: 'Public', subnetType: ec2.SubnetType.PUBLIC, cidrMask: 20 },
        { name: 'Application', subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS, cidrMask: 20 },
        { name: 'Data', subnetType: ec2.SubnetType.PRIVATE_ISOLATED, cidrMask: 20 },
      ],
    });

    const fastApiSecurityGroup = new ec2.SecurityGroup(this, 'FastApiSecurityGroup', {
      vpc,
      description: 'FastAPI ECS tasks',
    });
    const dashboardSecurityGroup = new ec2.SecurityGroup(this, 'DashboardSecurityGroup', {
      vpc,
      description: 'Dashboard ECS tasks',
    });
    const widgetSecurityGroup = new ec2.SecurityGroup(this, 'WidgetSecurityGroup', {
      vpc,
      description: 'Widget ECS tasks',
    });
    const textAgentSecurityGroup = new ec2.SecurityGroup(this, 'TextAgentSecurityGroup', {
      vpc,
      description: 'Text-agent Lambda',
    });
    const databaseSecurityGroup = new ec2.SecurityGroup(this, 'DatabaseSecurityGroup', {
      vpc,
      description: 'RDS PostgreSQL',
      allowAllOutbound: false,
    });

    const postgresPort = ec2.Port.tcp(5432);
    databaseSecurityGroup.addIngressRule(fastApiSecurityGroup, postgresPort, 'PostgreSQL from FastAPI');
    databaseSecurityGroup.addIngressRule(dashboardSecurityGroup, postgresPort, 'PostgreSQL from Dashboard');
    databaseSecurityGroup.addIngressRule(textAgentSecurityGroup, postgresPort, 'PostgreSQL from text-agent Lambda');

    const cacheSecurityGroup = new ec2.SecurityGroup(this, 'CacheSecurityGroup', {
      vpc,
      description: 'ElastiCache reply streams',
      allowAllOutbound: false,
    });
    const cachePorts = ec2.Port.tcpRange(6379, 6380);
    cacheSecurityGroup.addIngressRule(textAgentSecurityGroup, cachePorts, 'Reply streams from text-agent Lambda');
    cacheSecurityGroup.addIngressRule(fastApiSecurityGroup, cachePorts, 'Reply streams from FastAPI');

    const databaseName = 'miraai';
    const database = new rds.DatabaseInstance(this, 'Database', {
      engine: rds.DatabaseInstanceEngine.postgres({ version: rds.PostgresEngineVersion.VER_18 }),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
      databaseName,
      credentials: rds.Credentials.fromGeneratedSecret('postgres'),
      vpc,
      vpcSubnets: { subnetGroupName: 'Data' },
      securityGroups: [databaseSecurityGroup],
      publiclyAccessible: false,
      multiAz: false,
      allocatedStorage: 20,
      storageType: rds.StorageType.GP3,
      storageEncrypted: true,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const alb = new elbv2.ApplicationLoadBalancer(this, 'ApplicationLoadBalancer', {
      vpc,
      internetFacing: true,
      vpcSubnets: { subnetGroupName: 'Public' },
    });

    fastApiSecurityGroup.connections.allowFrom(alb, ec2.Port.tcp(8000), 'FastAPI from ALB');
    widgetSecurityGroup.connections.allowFrom(alb, ec2.Port.tcp(3000), 'Widget from ALB');
    dashboardSecurityGroup.connections.allowFrom(alb, ec2.Port.tcp(3000), 'Dashboard from ALB');

    const certificateArn = new cdk.CfnParameter(this, 'CertificateArn', {
      type: 'String',
      description: 'Regional ACM certificate ARN covering widget.shakmira.com and dashboard.shakmira.com',
    });
    const https = alb.addListener('Https', {
      port: 443,
      certificates: [elbv2.ListenerCertificate.fromArn(certificateArn.valueAsString)],
      defaultAction: elbv2.ListenerAction.fixedResponse(404),
    });

    const targetProps = { vpc, protocol: elbv2.ApplicationProtocol.HTTP, targetType: elbv2.TargetType.IP };
    const fastApiTargets = new elbv2.ApplicationTargetGroup(this, 'FastApiTargets', {
      ...targetProps, port: 8000, healthCheck: { path: '/health' },
    });
    const frontendProps = { ...targetProps, port: 3000, healthCheck: { path: '/robots.txt' } };
    const widgetTargets = new elbv2.ApplicationTargetGroup(this, 'WidgetTargets', frontendProps);
    const dashboardTargets = new elbv2.ApplicationTargetGroup(this, 'DashboardTargets', frontendProps);

    const widgetHost = elbv2.ListenerCondition.hostHeaders(['widget.shakmira.com']);
    const apiRule = new elbv2.ApplicationListenerRule(this, 'WidgetApiRule', {
      listener: https,
      priority: 1,
      conditions: [widgetHost, elbv2.ListenerCondition.pathPatterns(['/api/*'])],
      targetGroups: [fastApiTargets],
    });
    // FastAPI declares its routes without the Widget's public /api prefix.
    const apiResource = apiRule.node.defaultChild as elbv2.CfnListenerRule;
    apiResource.transforms = [{
      type: 'url-rewrite',
      urlRewriteConfig: { rewrites: [{ regex: '^/api/(.*)$', replace: '/$1' }] },
    }];
    https.addTargetGroups('WidgetRule', {
      priority: 2, conditions: [widgetHost], targetGroups: [widgetTargets],
    });
    https.addTargetGroups('DashboardRule', {
      priority: 3,
      conditions: [elbv2.ListenerCondition.hostHeaders(['dashboard.shakmira.com'])],
      targetGroups: [dashboardTargets],
    });

    const zone = route53.HostedZone.fromLookup(this, 'PublicHostedZone', {
      domainName: 'shakmira.com',
      privateZone: false,
    });
    const target = route53.RecordTarget.fromAlias(new route53Targets.LoadBalancerTarget(alb));
    new route53.ARecord(this, 'WidgetAlias', { zone, recordName: 'widget', target });
    new route53.ARecord(this, 'DashboardAlias', { zone, recordName: 'dashboard', target });

    const replyCache = new elasticache.CfnServerlessCache(this, 'ReplyCache', {
      serverlessCacheName: 'mira-test-replies',
      engine: 'valkey',
      connectionType: 'vpc',
      subnetIds: vpc.selectSubnets({ subnetGroupName: 'Data' }).subnetIds,
      securityGroupIds: [cacheSecurityGroup.securityGroupId],
    });
    const redisUrl = `rediss://${replyCache.attrEndpointAddress}:${replyCache.attrEndpointPort}`;

    const cluster = new ecs.Cluster(this, 'Cluster', {
      clusterName: 'mira-test',
      vpc,
    });

    

    const imageRepository = ecr.Repository.fromRepositoryName(this, 'MiraDevRepository', 'mira-test');

    const testLogOptions = {
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    };
    const widgetLogs = new logs.LogGroup(this, 'WidgetLogs', {
      ...testLogOptions, logGroupName: '/ecs/mira-test/widget',
    });
    const widgetTask = new ecs.FargateTaskDefinition(this, 'WidgetTask', {
      cpu: 256,
      memoryLimitMiB: 512,
      runtimePlatform: { operatingSystemFamily: ecs.OperatingSystemFamily.LINUX, cpuArchitecture: ecs.CpuArchitecture.ARM64 },
    });
    widgetTask.addContainer('Widget', {
      image: ecs.ContainerImage.fromEcrRepository(imageRepository, 'widget-v1'),
      portMappings: [{ containerPort: 3000 }],
      environment: { ORIGIN: 'https://widget.shakmira.com', FASTAPI_BASE_URL: 'https://widget.shakmira.com/api/' },
      logging: ecs.LogDriver.awsLogs({ logGroup: widgetLogs, streamPrefix: 'widget' }),
    });

    const widgetService = new ecs.FargateService(this, 'WidgetService', {
      cluster,
      taskDefinition: widgetTask,
      desiredCount: 1,
      vpcSubnets: { subnetGroupName: 'Application' },
      securityGroups: [widgetSecurityGroup],
    });
    widgetTargets.addTarget(widgetService);

    const queue = new sqs.Queue(this, 'mira-test-queue', {
      visibilityTimeout: cdk.Duration.seconds(180),
      queueName: "mira-test-queue"
    });
    
    const fastApiLogs = new logs.LogGroup(this, 'FastApiLogs', {
      ...testLogOptions, logGroupName: '/ecs/mira-test/fastapi',
    });
    const fastApiTask = new ecs.FargateTaskDefinition(this, 'FastApiTask', {
      cpu: 256,
      memoryLimitMiB: 512,
      runtimePlatform: { operatingSystemFamily: ecs.OperatingSystemFamily.LINUX, cpuArchitecture: ecs.CpuArchitecture.ARM64 },
    });
    fastApiTask.addContainer('FastApi', {
      image: ecs.ContainerImage.fromEcrRepository(imageRepository, 'fastapi-v1'),
      portMappings: [{ containerPort: 8000 }],
      environment: {
        SQS_QUEUE_ID: queue.queueUrl,
        DATABASE_URL: `postgresql+psycopg://${database.dbInstanceEndpointAddress}:${database.dbInstanceEndpointPort}/${databaseName}?sslmode=require`,
        REDIS_URL: redisUrl,
        REDIS_CLUSTER_MODE: 'true',
      },
      secrets: {
        PGUSER: ecs.Secret.fromSecretsManager(database.secret!, 'username'),
        PGPASSWORD: ecs.Secret.fromSecretsManager(database.secret!, 'password'),
      },
      logging: ecs.LogDriver.awsLogs({ logGroup: fastApiLogs, streamPrefix: 'fastapi' }),
    });
    queue.grant(fastApiTask.taskRole, 'sqs:SendMessage');

    const fastApiService = new ecs.FargateService(this, 'FastApiService', {
      cluster,
      taskDefinition: fastApiTask,
      desiredCount: 1,
      vpcSubnets: { subnetGroupName: 'Application' },
      securityGroups: [fastApiSecurityGroup],
    });
    fastApiTargets.addTarget(fastApiService);

    const agent = new lambda.DockerImageFunction(this, 'TextAgent', {
      vpc,
      vpcSubnets: { subnetGroupName: 'Application' },
      securityGroups: [textAgentSecurityGroup],
      environment: {
        REDIS_CLUSTER_MODE: 'true',
        REDIS_URL: redisUrl,
        DATABASE_SECRET_ARN: database.secret!.secretArn,
      },
      code: lambda.DockerImageCode.fromEcr(imageRepository, { tagOrDigest: 'test-003' }),
      architecture: lambda.Architecture.ARM_64,
      timeout: cdk.Duration.seconds(60),
      memorySize: 512,
    });
    const openaiSecret = secretsmanager.Secret.fromSecretNameV2(this, 'OpenAISecret', 'openai_api_key');
    openaiSecret.grantRead(agent);
    database.secret!.grantRead(agent);
    agent.addEventSource(new SqsEventSource(queue, { batchSize: 1 }));




    new cdk.CfnOutput(this, 'RepositoryUri', { value: imageRepository.repositoryUri });
    new cdk.CfnOutput(this, 'QueueUrl', { value: queue.queueUrl });
  }
}
