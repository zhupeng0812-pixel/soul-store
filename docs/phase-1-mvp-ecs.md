
项目早期，主要使用阿里云ECS作为主要的壳资源，需要在soulstore-core和soul-ui上管理我们的ECS资源。


梳理下ecs-shell-soul-user的关系
一个用户（user），有一个灵魂（soul），一个灵魂有多个shell
一个ecs可被注册为一个shell

ecs是shell模块的子模块，是shell的资源池

mvp阶段，实现各个模块解耦，各个功能单一可控：
1、ECS在soul-ui上手动创建
2、soul-ui上可手动下发命令行，通过core远程ssh来让ecs执行
3、ecs执行soul-agent命令，注册为shell

core和ui主要的功能模块和需求：
1、ECS清单管理，ECS的增、删、改、查
2、可通过soulstore-core来控制创建的ecs，远程执行脚本，后续可远程调用soul-agent来注册shell
3、ecs清单和详情，可查看ecs是否被注册为shell，以及注册的基本信息
5、soul详情中，可查看当前soul已经占据了几个shell

