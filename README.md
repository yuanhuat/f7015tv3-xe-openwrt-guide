# ZXHN F7015TV3-XE 刷 ZWRT / OpenWrt 实机记录

> 一台 **中兴 ZXHN F7015TV3-XE** 原厂光猫，免拆机、免 TTL，刷入 **ZWRT（ImmortalWrt 25.12）** 并完成 **10G-EPON 光口注册 + VLAN 41 PPPoE 拨号** 的完整过程记录。

## 设备信息

| 项目 | 值 |
|---|---|
| 型号 | ZTE ZXHN F7015TV3-XE（电信，vid=1） |
| SoC | ZX279133（双核 A53 + NPU） |
| 内存 / 闪存 | 512 MiB DDR / 256 MiB SPI-NAND |
| 光口 | GN28L97，10G-EPON / XG-PON |
| 网口 | 1×2.5G（RTL8221B）+ 3×1G |
| 原厂 U-Boot | V4.3.0P1N16 |
| 原厂系统 | Linux 5.4.196 / BusyBox 1.17.2 |
| 最终系统 | ZWRT 25.12-SNAPSHOT / Linux 7.3.10 |

## 结果

- 光口：`EPON_LINK_UP`，LOID 认证 `authenticated`
- 宽带：`pon.41`（VLAN 41）PPPoE 拨号成功，拿到公网 IP，ping 通
- 光猫本身做路由 + NAT，**OpenClash 保留可用**（未走桥接）

## 关键结论（先看这里）

1. **宽带业务是 VLAN 41，不是 untagged。** 这是最容易卡住的一步：在裸 `pon` 接口拨号永远收不到 PADO，必须建 `pon.41` 子接口。
   VLAN 从**原厂配置备份解密**得到，不要猜（不同线路 VLAN 不同）。
2. **光口模式要改成 `10gepon_asym`**（默认是 `xgpon`），改完要重启一次。
3. **LOID 要手动填**（ZWRT 默认不回填原厂 LOID）。
4. **U-Boot 环境变量**决定启动链：先 flash kernel → 失败则 TFTP 拉内存版 → 再失败回退 `zxboot`。

## 固件

固件体积较大，放在 [Releases](https://github.com/yuanhuat/f7015tv3-xe-openwrt-guide/releases)：

| 文件 | 用途 |
|---|---|
| `zwrt-f7015tv3-openclash-myos-v4.6-sysupgrade.bin` | 正式固件（社区定制版，实际刷机用的） |
| `zwrt-zte-zx279133-zte_f7015tv3-squashfs-sysupgrade.bin` | 官方 ZWRT 标准版（自编译） |
| `F7015TV3-initramfs.itb` | 内存版，**只能 TFTP 引导** |
| `SHA256SUMS` | 校验清单 |

> ⚠️ `initramfs.itb` 绝不能当 sysupgrade 包刷。

## 内置插件

固件已内置以下插件（首次启动自动生效，无需手动安装）：

| 插件 | 用途 |
|---|---|
| OpenClash | 代理（含 fake-ip DNS、规则分流） |
| WireGuard | VPN（luci-proto-wireguard + wireguard-tools + kmod-wireguard） |
| DDNS | 动态域名 |
| ttyd | Web 终端 |
| vnstat2 | 流量统计 |
| https-dns-proxy | DoH 上游 DNS |
| wakeonlan | 网络唤醒 |
| watchcat | 断网自动重启 |
| commands | 自定义命令按钮 |
| nlbwmon | 按设备流量统计 |
| arpbind | IP/MAC 绑定 |
| upnp | UPnP/NAT-PMP |
| zte-sqm | ZTE NPU 限速/QoS |
| adblock-fast | DNS 去广告（轻量） |
| tcpdump / mtr / ethtool / ip-full | 抓包与网络诊断 |

内核与启动优化（首次启动脚本自动设置）：

| 项目 | 内容 |
|---|---|
| 拥塞控制 | BBR（`firewall.@defaults[0].tcpcca=bbr`） |
| 队列调度 | fq |
| sysctl | somaxconn 8192、conntrack 262144、tcp_fastopen 3 等 |
| IPv6 | 自动创建 wan6（dhcpv6 + 前缀请求） |
| DHCP | 自动 `dhcp.lan.force=1` 并补 `/bin/ipcalc` 链接 |

## 一键更新固件

固件内置 `/usr/bin/fw-update`，**在光猫本机执行**，不需要电脑：

```sh
fw-update check    # 只检查有没有新版本
fw-update          # 下载 + 校验 SHA256 + sysupgrade（保留配置）
```

也可以从 **LuCI → 系统 → 自定义命令** 点按钮（首次启动会自动注册）：

| 按钮 | 命令 |
|---|---|
| 检查固件更新 | `/usr/bin/fw-update check` |
| 一键更新固件（下载校验后刷入，保留配置） | `/usr/bin/fw-update` |

### 它做了什么

1. 从 `releases.atom` 取最新 tag（**只认 `build-` 前缀**，仓库里
   `fw-backup-*` 是固件备份 Release，绝不会被当成升级目标）
2. 下载 `SHA256SUMS`，从里面挑出 sysupgrade 镜像名
3. 下载镜像，`sha256sum -c` 校验
4. 检查 tar 结构里是否有 `sysupgrade-*/root`
5. `sysupgrade` 刷入 —— **不加 `-n`，保留配置**

### 两个实机踩过的坑

| 坑 | 处理 |
|---|---|
| 光猫直连 github.com 超时/TLS 失败、API 403 限流 | 默认走 `gh-proxy.com` 镜像；可用 `FW_MIRROR` 覆盖，设为空则直连 |
| 版本检测可能把备份 Release 当最新版 | 用 `FW_TAG_PREFIX`（默认 `build-`）过滤，找不到就明确报「还没有自动构建的 Release」 |

### 自动构建

`build.yml` 有定时任务（每天北京 02:00）：

- 先 `git ls-remote` 比对上游 HEAD 与固定提交，**没变就跳过构建**
- 有变化时仍按**固定提交**构建，只在 Summary 提示「上游已前进」
- 定时构建成功会**自动发布 prerelease**（tag `build-<run_number>`）
- 手动触发（workflow_dispatch）只构建不发布，可用 `upstream` 输入指定提交

## 目录

- [docs/01-准备与前置条件.md](docs/01-准备与前置条件.md)
- [docs/02-备份全部分区.md](docs/02-备份全部分区.md)
- [docs/03-编译固件.md](docs/03-编译固件.md)
- [docs/04-写U-Boot环境并刷机.md](docs/04-写U-Boot环境并刷机.md)
- [docs/05-原厂配置解密与VLAN.md](docs/05-原厂配置解密与VLAN.md)
- [docs/06-拨号与收尾.md](docs/06-拨号与收尾.md)
- [docs/07-回退与排错.md](docs/07-回退与排错.md)
- [scripts/](scripts/) 通用脚本

## 风险提示

- 刷机有变砖风险。**务必先完整备份全部分区并校验**，这是唯一的回退保障。
- `parameter tags`（含光模块校准、SN/MAC/LOID）**绝对不能擦写**。
- 不同批次 / 不同运营商版本分区布局可能不同，**以你机器的 `cat /proc/mtd` 为准**。
- 本仓库不包含任何人的备份、配置、账号密码、LOID、SN、MAC。

## 致谢

- [fxfall/ZWRT](https://github.com/fxfall/ZWRT) 上游固件
- [zxl8888888888/zte-7015tv3](https://github.com/zxl8888888888/zte-7015tv3) 社区定制版与免拆机记录
- [fxfall/ZWRT Issue #718](https://github.com/fxfall/ZWRT/issues/718) 免 TTL 实录
- [OpticalNetworkTerminal/zte-cfgs](https://github.com/OpticalNetworkTerminal/zte-cfgs) 原厂配置解密工具