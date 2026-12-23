# OCI ARM Retry · macOS / Ubuntu

在 macOS 或 Ubuntu 上轮询 Oracle Cloud 凤凰城区域的 Ampere A1 容量。先申请一台 1 OCPU、6 GB 内存的 Ubuntu 24.04 ARM 实例，运行后尝试在同一台机器上扩到 2 OCPU、12 GB。启动盘为 50 GB，分配公网 IPv4。

**启动后会实际创建云资源。** 请先核对 [Oracle 免费额度](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) 和账户用量。脚本检查可见实例及卷，无法保证账单为零。[原机扩容可能重启实例](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/resizinginstances.htm)，建议确认扩容完成后再部署服务。

## Ubuntu 服务器

参见 [Ubuntu 安装、迁移和 SSH 管理](ubuntu/README.md)。服务器使用 systemd 开机自启，Mac 关机后仍可运行。两端共用同一份 Python 代码，请只运行一个任务。

登录服务器后实时查看日志和检查服务状态。

```bash
tail -n 50 -F ~/.oci/arm-retry/provision.log
# 按 Ctrl+C 退出日志查看
systemctl status oci-arm-retry --no-pager
```

## 分阶段自动扩容

双击「编辑扩容配置.command」修改本机的 `~/.oci/arm-retry/resize.json`。仓库里的同名文件只在首次安装时复制。保持 JSON 纯文本格式。

```json
{
  "stages": [[2, 12], [4, 24]],
  "allow_paid_resize": false
}
```

- 初始申请固定为 1 OCPU、6 GB。每档依次填写 OCPU 和内存 GB，按升序排列，最高支持 4 OCPU、24 GB。空数组只申请初始规格。
- 默认只执行到 2 核 12 GB。设为 `true` 后启用超出免费上限的档位。**4 核 24 GB 持续运行可能产生费用**，免费账号也可能被拒绝。脚本不会升级账号。每次变更规格都可能重启实例。
- 每次扩容前重新读取配置。确认实例处于 RUNNING 且已达到上一档，才会提交下一档。缺货时保留原机重试。修改配置不会撤销已提交的请求，也不会自动缩容或消除已经产生的费用。
- 如果已经在 2 核 12 GB 完成，修改配置后再次双击「启动抢机.command」。脚本只会复查带有原任务标签的同一台实例。不要删除 state.json。
- 运行 `~/.oci/arm-retry/cli/bin/python -B test_resize.py` 可在仓库目录执行离线模拟测试。

## 运行策略

- 每轮依次尝试可用域。明确缺货时切换到下一个域，全部缺货后随机等待 480～600 秒。每轮有 5% 概率再等 15～45 分钟。
- 创建超时会保留请求参数和重试令牌。收到创建限流响应后等待 15 分钟。请求结果超过 23 小时仍未确认时暂停。
- 实例创建后按 ID 和任务标签核验身份。扩容缺货时保留原机，通常隔 270～330 秒再试。确认目标规格正在运行后结束。
- Mac 通过 LaunchAgent 在用户登录后运行，关机或睡眠时暂停。Ubuntu 使用 systemd。不要在多台电脑上同时运行同一账号的任务。

## macOS 首次安装

需要 macOS、Python 3、可使用 OCI API 的账号，以及主区域 us-phoenix-1 下根区间中的区域性公网子网。默认子网名称为 `public subnet-vcn-arm-free`，如名称不同请先编辑 guard.py。脚本不创建网络或开放端口。账号需要相应的区间、实例、存储、镜像、虚拟网络查询权限及实例创建与更新权限。

1. 在仓库目录中运行 `bash install.sh`。安装器遇到已有服务会退出。已经在使用这套脚本的电脑无需重复安装。
2. 将 [OCI API 配置](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/sdkconfig.htm) 的 DEFAULT 配置写入 `~/.oci/arm-retry/config`，设置正确的 key_file 和 region。私钥仅保存在本地。
3. 准备专用 SSH 密钥。已有 login 和 login.pub 时跳过生成步骤。

```bash
cd ~/.oci/arm-retry
chmod 600 config
ssh-keygen -t ed25519 -f login
./cli/bin/python guard.py --inspect
```

检查输出中的区域、网络与资源。检查命令只读，输出可能包含账户标识，请勿公开。确认后回到仓库目录，双击「启动抢机.command」。停止任务会关闭登录自启，已创建的实例仍会保留。

## macOS 管理和通知

| 文件 | 作用 |
| --- | --- |
| 启动抢机.command / 停止抢机.command | 控制本机任务 |
| 抢机统计.command / 查看日志.command | 查看轮询次数、结果和时间 |
| 查看抢机日报.command | 打开本地 HTML 日报，按本地时间汇总 |
| 查看登录信息.command | 读取公网 IP 和 Ubuntu SSH 命令 |
| 配置微信推送.command | 可选。输入 PushPlus 令牌并发送测试通知 |

运行中的服务在早上 8 点或之后尝试推送昨日摘要。PushPlus 只接收状态与统计。令牌存放在运行目录的 pushplus_token 文件中。删除该文件即可关闭微信推送。桌面通知受 macOS 通知权限影响。

运行目录为 `~/.oci/arm-retry/`。请勿上传此目录或在任务运行时清空 state.json。异常停止时先检查日志和云端实例状态。

## 致谢

基于 [Khanaliasad/oci-arm-retry](https://github.com/Khanaliasad/oci-arm-retry) 改写，参考 [FBX-Dev/oracle-cloud-a1-grab](https://github.com/FBX-Dev/oracle-cloud-a1-grab) 的轮询和日报设计。保留原 MIT 许可。
