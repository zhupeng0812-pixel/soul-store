
## 总体任务
1、ECS手动创建并注册到soulstore-core中
2、利用docker-compose自动部署openclaw实例
3、开发bridge-plugin和bridge-server，实现gateway的通信
4、开发聊天界面，经过bridge可与openclaw gateway通信

## 部署方案
在core中注册3个ecs
通过一个docker-compose来部署实例
脚本化，通过一个中心服务器，在多个openclaw-runner服务器上跑实例
先采购3台服务器，每台支撑30个openclaw实例
脚本动态生成docker-compose，然后ssh去部署实例

## Bridge Plugin开发
bridge-plugin是要给openclaw和nanobot使用的插件
bridge-server可以集成到core代码中，提供api和连接openclaw实例

## 聊天界面
先开发集成到soul-ui的聊天界面，先不用开发客户端，目前也还没有开启客户端项目

## 计划
1、先配置单个docker-compose，可以按照配置来生成需要的实例
2、开发批量配置脚本
3、开发bridge-server和bridge-plugin
4、更新部署脚本
5、接入当前的soulstore-core平台
6、soul-ui开发和shell对话的界面，使用bridge-api来通信

