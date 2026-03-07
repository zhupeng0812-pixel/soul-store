# -*- coding: utf-8 -*-
# This file is auto-generated, don't edit it. Thanks.
import sys

from typing import List

from alibabacloud_ecs20140526.client import Client as ECSClient
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_darabonba_env.client import Client as EnvClient
from alibabacloud_darabonba_number.client import Client as NumberClient
from alibabacloud_ecs20140526 import models as ecs_models
from alibabacloud_tea_console.client import Client as ConsoleClient
from alibabacloud_tea_util.client import Client as UtilClient


class Sample:
    def __init__(self):
        pass

    @staticmethod
    def initialization(
        region_id: str,
    ) -> ECSClient:
        """
        Initialization  初始化公共请求参数
        """
        config = open_api_models.Config()
        # 您的AccessKey ID
        config.access_key_id = EnvClient.get_env('ACCESS_KEY_ID')
        # 您的AccessKey Secret
        config.access_key_secret = EnvClient.get_env('ACCESS_KEY_SECRET')
        # 您的可用区ID
        config.region_id = region_id
        return ECSClient(config)

    @staticmethod
    def main(
        args: List[str],
    ) -> None:
        # 地域Id
        region_id = args[0]
        # 镜像 ID，启动实例时选择的镜像资源。
        image_id = args[1]
        # 实例规格
        instance_type = args[2]
        # 新创建实例所属于的安全组 ID。
        security_group_id = args[3]
        # 虚拟交换机 ID。
        v_switch_id = args[4]
        # 公网出带宽最大值，单位为 Mbit/s。取值范围：0~100。 默认值：0。
        internet_max_bandwidth_out = NumberClient.parse_int(args[5])
        # 网络计费类型。取值范围：
        # PayByBandwidth: 按固定带宽计费。
        # PayByTraffic: 按使用流量计费。
        # 默认值：PayByTraffic。
        internet_charge_type = args[6]
        # 系统盘大小
        size = args[7]
        # 系统盘的云盘种类
        category = args[8]
        # ECS实例的计费方式
        # PrePaid：包年包月
        # PostPaid：按量付费
        instance_charge_type = args[9]
        client = Sample.initialization(region_id)
        # 批量创建实例
        Sample.run_instances(client, region_id, image_id, instance_type, security_group_id, v_switch_id, internet_max_bandwidth_out, internet_charge_type, size, category, instance_charge_type)

    @staticmethod
    async def main_async(
        args: List[str],
    ) -> None:
        # 地域Id
        region_id = args[0]
        # 镜像 ID，启动实例时选择的镜像资源。
        image_id = args[1]
        # 实例规格
        instance_type = args[2]
        # 新创建实例所属于的安全组 ID。
        security_group_id = args[3]
        # 虚拟交换机 ID。
        v_switch_id = args[4]
        # 公网出带宽最大值，单位为 Mbit/s。取值范围：0~100。 默认值：0。
        internet_max_bandwidth_out = NumberClient.parse_int(args[5])
        # 网络计费类型。取值范围：
        # PayByBandwidth: 按固定带宽计费。
        # PayByTraffic: 按使用流量计费。
        # 默认值：PayByTraffic。
        internet_charge_type = args[6]
        # 系统盘大小
        size = args[7]
        # 系统盘的云盘种类
        category = args[8]
        # ECS实例的计费方式
        # PrePaid：包年包月
        # PostPaid：按量付费
        instance_charge_type = args[9]
        client = Sample.initialization(region_id)
        # 批量创建实例
        await Sample.run_instances_async(client, region_id, image_id, instance_type, security_group_id, v_switch_id, internet_max_bandwidth_out, internet_charge_type, size, category, instance_charge_type)

    @staticmethod
    def run_instances(
        client: ECSClient,
        region_id: str,
        image_id: str,
        instance_type: str,
        security_group_id: str,
        v_switch_id: str,
        internet_max_bandwidth_out: int,
        internet_charge_type: str,
        size: str,
        category: str,
        instance_charge_type: str,
    ) -> None:
        """
        RunInstances    通过备选实例规格创建ECS实例最佳实践
        该场景中，在调用RunInstances创建ECS实例时判断是否发生库存不足等错误，如果发生错误，将调用DescribeRecommendInstanceType查询备选实例，然后通过备选实例规格重新创建ECS实例。
        """
        request_1 = ecs_models.RunInstancesRequest(
            region_id=region_id,
            image_id=image_id,
            instance_type=instance_type,
            security_group_id=security_group_id,
            v_switch_id=v_switch_id,
            instance_name='MyFirstEcsInstance',
            description='MyFirstEcsInstance',
            internet_max_bandwidth_out=internet_max_bandwidth_out,
            internet_charge_type=internet_charge_type,
            instance_charge_type=instance_charge_type,
            # 批量创建五台ECS实例，如果不设置该参数，默认创建一台ECS实例。,
            # amount = 5,,
            # 如果缺少库存可以接受的最低创建数量。,
            # minAmount = 2,,
            # 打开预检参数功能，不会实际创建ECS实例，只检查参数正确性、用户权限或者ECS库存等问题。,
            # 实际情况下，设置了DryRun参数后，Amount必须为1，MinAmount必须为空，您可以根据实际需求修改代码。,
            dry_run=True,
            system_disk=ecs_models.RunInstancesRequestSystemDisk(
                size=size,
                category=category
            )
        )
        try:
            ConsoleClient.log('--------------------批量创建实例开始--------------------')
            responces = client.run_instances(request_1)
            ConsoleClient.log(f'--------------------创建实例成功，实例ID:{UtilClient.to_jsonstring(responces.body.instance_id_sets.instance_id_set)}--------------------')
        except Exception as error:
            ConsoleClient.log(f'--------------------创建实例失败:{UtilClient.to_jsonstring(error.code)}--------------------')

    @staticmethod
    async def run_instances_async(
        client: ECSClient,
        region_id: str,
        image_id: str,
        instance_type: str,
        security_group_id: str,
        v_switch_id: str,
        internet_max_bandwidth_out: int,
        internet_charge_type: str,
        size: str,
        category: str,
        instance_charge_type: str,
    ) -> None:
        """
        RunInstances    通过备选实例规格创建ECS实例最佳实践
        该场景中，在调用RunInstances创建ECS实例时判断是否发生库存不足等错误，如果发生错误，将调用DescribeRecommendInstanceType查询备选实例，然后通过备选实例规格重新创建ECS实例。
        """
        request_1 = ecs_models.RunInstancesRequest(
            region_id=region_id,
            image_id=image_id,
            instance_type=instance_type,
            security_group_id=security_group_id,
            v_switch_id=v_switch_id,
            instance_name='MyFirstEcsInstance',
            description='MyFirstEcsInstance',
            internet_max_bandwidth_out=internet_max_bandwidth_out,
            internet_charge_type=internet_charge_type,
            instance_charge_type=instance_charge_type,
            # 批量创建五台ECS实例，如果不设置该参数，默认创建一台ECS实例。,
            # amount = 5,,
            # 如果缺少库存可以接受的最低创建数量。,
            # minAmount = 2,,
            # 打开预检参数功能，不会实际创建ECS实例，只检查参数正确性、用户权限或者ECS库存等问题。,
            # 实际情况下，设置了DryRun参数后，Amount必须为1，MinAmount必须为空，您可以根据实际需求修改代码。,
            dry_run=True,
            system_disk=ecs_models.RunInstancesRequestSystemDisk(
                size=size,
                category=category
            )
        )
        try:
            ConsoleClient.log('--------------------批量创建实例开始--------------------')
            responces = await client.run_instances_async(request_1)
            ConsoleClient.log(f'--------------------创建实例成功，实例ID:{UtilClient.to_jsonstring(responces.body.instance_id_sets.instance_id_set)}--------------------')
        except Exception as error:
            ConsoleClient.log(f'--------------------创建实例失败:{UtilClient.to_jsonstring(error.code)}--------------------')


if __name__ == '__main__':
    Sample.main(sys.argv[1:])
