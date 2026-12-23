# Ubuntu 部署和 SSH 管理

适用于 Ubuntu 24.04，使用普通用户 `ubuntu`、主目录 `/home/ubuntu` 和 systemd。服务沿用北京时间，重启系统后自动启动。只启动一个任务，避免多个客户端重复申请。默认不启用可能付费的 4C24G，详见[扩容配置](../README.md#分阶段自动扩容)。

## 登录后看日志

```bash
tail -n 50 -F ~/.oci/arm-retry/provision.log
```

按 Ctrl+C 只会退出查看。检查运行和自启状态，或排查启动时的错误。

```bash
systemctl status oci-arm-retry --no-pager
systemctl is-enabled oci-arm-retry
sudo journalctl -u oci-arm-retry -n 50 --no-pager
```

## 新服务器安装

从仓库根目录执行。安装脚本不会启动抢机或覆盖已有服务。

```bash
sudo apt-get update
sudo apt-get install -y python3-venv openssl
bash ubuntu/install.sh
cd ~/.oci/arm-retry
umask 077
```

1. 生成服务器专用 API 密钥。将 api_public.pem 登记到 OCI 用户的 API 密钥页面。将控制台配置预览保存为当前目录的 config，使用 DEFAULT 配置和 `key_file=/home/ubuntu/.oci/arm-retry/api.pem`。该密钥继承用户权限，停用服务器时请在控制台撤销。
2. 将自己电脑上的 SSH 登录**公钥**复制到服务器的 `~/.oci/arm-retry/login.pub`。这个公钥用于新建的 ARM 主机，私钥留在自己电脑上。
3. 按[主文档](../README.md)核对凤凰城主区域、权限和公网子网。默认子网名称在 guard.py 中设置。不要把 config、密钥、日志、状态文件或推送令牌提交到仓库。

生成 API 密钥的命令仅在没有已有密钥时执行。

```bash
test ! -e api.pem && openssl genrsa -out api.pem 2048
openssl rsa -in api.pem -pubout -out api_public.pem
cat api_public.pem
```

配置完毕后执行只读检查。确认输出显示计划且账户有可用额度，再启动服务。

```bash
chmod 600 config api.pem
test -s login.pub && ./cli/bin/python guard.py --inspect
cat resize.json
```

从 Mac 迁移时，先使用「停止抢机.command」关闭原任务和登录自启，确认无创建请求在途，再将同一账号的 state.json 和 provision.log 复制到服务器运行目录以继承记录。运行配置按需单独调整。

```bash
sudo systemctl enable --now oci-arm-retry
# 停止任务并关闭开机自启，不删除云端实例
# sudo systemctl disable --now oci-arm-retry
```

修改运行目录里的 resize.json 可调整扩容计划。服务只在任务未完成时读取下一档。已完成的任务重启后会退出，请保留 state.json。可选执行 `./cli/bin/python extras.py` 配置微信通知。服务器不发送 Mac 桌面通知。新实例的公网 IP 和 SSH 示例保存在 RESULT.txt，登录时请在自己的电脑上指定匹配的私钥。

## 从电脑远程管理

在本机仓库根目录运行，将 `my-oci` 替换为自己的 SSH 别名或 `ubuntu@主机名`。端口和身份文件沿用本机 SSH 配置。

```bash
bash ubuntu/remote.sh my-oci status
bash ubuntu/remote.sh my-oci logs
bash ubuntu/remote.sh my-oci report
bash ubuntu/remote.sh my-oci push
```
