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
- 光猫本身做路由 + NAT，**代理插件可用**（homeproxy/sing-box，未走桥接）

## 关键结论（先看这里）

1. **宽带业务是 VLAN 41，不是 untagged。** 这是最容易卡住的一步：在裸 `pon` 接口拨号永远收不到 PADO，必须建 `pon.41` 子接口。
   VLAN 从**原厂配置备份解密**得到，不要猜（不同线路 VLAN 不同）。
2. **光口模式要改成 `10gepon_asym`**（默认是 `xgpon`），改完要重启一次。
3. **LOID 要手动填**（ZWRT 默认不回填原厂 LOID）。
4. **U-Boot 环境变量**决定启动链：先 flash kernel → 失败则 TFTP 拉内存版 → 再失败回退 `zxboot`。
5. **ARM + 硬件 offload 下不要开 RPS/packet_steering。** 社区实测（OpenWrt-NetTune）
   开了硬件加速的 ARM 路由器再开数据包引导可能反而变慢。本机 `flow_offloading_hw=1`，
   `packet_steering=0`、RPS 全 0 是正确配置。
6. **SQM 与硬件 offload 互斥**（OpenWrt 官方 Wiki）。本机 SQM 关、硬件 offload 开。
7. **`nf_conntrack_max` 会被"启动太早"吃掉。** sysctl 服务在 S11 跑，而 `nf_conntrack`
   由 firewall(S19) 按需加载；S11 时 `/proc/sys/net/netfilter/` 还没这些文件，
   `sysctl -e` 静默跳过，内核按默认 buckets 算出 131072。修法：加一个 S99 的
   `sysctl-late` 服务再应用一次。

## 固件

固件体积较大，放在 [Releases](https://github.com/yuanhuat/f7015tv3-xe-openwrt-guide/releases)：

当前保留两个 Release：

| Release | 内容 |
|---|---|
| **`build-12`**（Latest） | 自编译定制版：BBR/fq、DHCP 修复、IPv6、homeproxy、fwupdate、adblock-fast 等 |
| `fw-backup-20261230` | 原厂 + 社区版备份（救砖用，**勿删**） |

`build-12` 里有两个镜像，**内容完全相同**：
- `...-r<count>-<hash>.bin` —— 给 LuCI 固件更新页识别用（带 revision 后缀）
- `...-squashfs-sysupgrade.bin` —— 标准名

> 旧的 OpenClash 版本（build-5/8/9/10）已删除。

## 内置插件

固件已内置以下插件（首次启动自动生效，无需手动安装）：

| 插件 | 用途 |
|---|---|
| **homeproxy**（sing-box） | 代理（sing-box 内核，ImmortalWrt 官方插件） |
| WireGuard | VPN（luci-proto-wireguard + wireguard-tools + kmod-wireguard） |
| DDNS | 动态域名 |
| ttyd | Web 终端 |
| vnstat2 | 流量统计 |
| ~~https-dns-proxy~~ | **build-12 起关闭**（与 homeproxy 的 DNS 重复） |
| wakeonlan | 网络唤醒 |
| watchcat | 断网自动重启 |
| commands | 自定义命令按钮 |
| nlbwmon | 按设备流量统计 |
| arpbind | IP/MAC 绑定 |
| upnp | UPnP/NAT-PMP |
| zte-sqm | ZTE NPU 限速/QoS |
| adblock-fast | DNS 去广告（build-12 起默认开启，Hagezi Pro + OISD Big） |
| **fwupdate** + luci-app-fwupdate | **固件更新页**（系统 → Firmware Update） |
| tcpdump / mtr / ethtool / ip-full | 抓包与网络诊断 |

内核与启动优化（首次启动脚本自动设置）：

| 项目 | 内容 |
|---|---|
| 拥塞控制 | BBR（`firewall.@defaults[0].tcpcca=bbr`） |
| 队列调度 | fq |
| sysctl | 16MB 缓冲、backlog 10000、conntrack 262144、tcp_fastopen 3、no_metrics_save |
| conntrack 时机 | S99 `sysctl-late` 再应用一次（见关键结论 7） |
| IPv6 | 自动创建 wan6（dhcpv6 + 前缀请求） |
| DHCP | 自动 `dhcp.lan.force=1` 并补 `/bin/ipcalc` 链接 |
| watchcat | ping 目标改为 4 个国内地址（223.5.5.5 等），避免 8.8.8.8 高延迟误重启 |

## 更新固件

有**两条路**，都保留配置：

### 1. LuCI 页面（推荐）

**系统 → Firmware Update**（`luci-app-fwupdate`，基于上游 `fwupdate`）。

- 自动检查 / 手动检查
- 显示版本、Release 说明、下载进度
- 下载后校验 SHA256 再升级
- 可「忽略此版本」

命令行等价：

```sh
fwupdate status     # 看当前状态（JSON）
fwupdate check      # 查最新 Release
fwupdate download   # 下载并校验
fwupdate upgrade    # 刷入（默认保留配置）
```

### 2. 自定义命令按钮（`fw-update`）

**系统 → 自定义命令**，首次启动自动注册：

| 按钮 | 命令 |
|---|---|
| 检查固件更新 | `/usr/bin/fw-update check` |
| 一键更新固件（下载校验后刷入，保留配置） | `/usr/bin/fw-update` |

`fw-update` 是自写脚本，**只认 `build-` 前缀的 tag**（`fw-backup-*` 是备份 Release，
绝不会被当成升级目标），从 `releases.atom` 取版本，走官方 GitHub 下载，校验 SHA256 后 `sysupgrade`。

### 实机踩过的坑

| 坑 | 处理 |
|---|---|
| fwupdate 要求镜像名以 `-r<count>-<hash>.bin` 结尾 | 构建时额外生成带 revision 的别名（内容相同） |
| fwupdate 跳过 prerelease | 定时构建发布正式 Release（不带 `--prerelease`） |
| `DISTRIB_REVISION` 的 count 为 0（浅克隆导致） | checkout 加 `fetch-depth: 0` 拉全历史 |
| GitHub API 未认证限 60 次/小时，出口 IP 共享时 403 | 等一小时自动恢复；fwupdate 每天只查一次 |
| 光猫直连 github.com 有时超时/TLS 失败 | `fw-update` 默认走 `gh-proxy.com`；`fwupdate` 走官方，可用 `mirror` 加速 |

### 自动构建

`build.yml` 有定时任务（每天北京 02:00）：

- 先 `git ls-remote` 比对上游 HEAD 与固定提交，**没变就跳过构建**
- 有变化时仍按**固定提交**构建，只在 Summary 提示「上游已前进」
- **定时**构建成功会**自动发布 Release**（tag `build-<run_number>`，正式版，非 prerelease）
- **手动**触发（workflow_dispatch）只构建不发布，可用 `upstream` 输入指定提交

> 为什么手动不发布：手动触发多为调试，避免刷出半成品版本。要发布就等定时，或手动 `gh release create`。

## 插件优化（build-12）

首次启动脚本 `96-zte-plugin-optimize` 做了这些调整（都经实机验证）：

| 项 | 处理 | 原因 |
|---|---|---|
| **https-dns-proxy** | **关闭** | dnsmasq 上游已指向 homeproxy 的 `127.0.0.1#5333`，它只是空转；还会用 nftables 把 LAN 的 53 重定向到自己，与 homeproxy 的 DNS 劫持叠加 |
| **dnsmasq 缓存** | `cachesize: 0 → 1500` | 默认 0 = 完全不缓存，每次查询都往上转发 |
| **adblock-fast** | **开启** | 默认关闭且 16 个 blocklist 全部没勾选（这会导致启动失败） |
| 规则源 | Hagezi - Pro + OISD - Big | 实测拦截 **361,024** 个域名 |
| 依赖 | gawk / grep / sed / coreutils-sort | adblock-fast 推荐依赖，缺了会告警 |

验证方式：

```sh
/etc/init.d/adblock-fast status      # is blocking 361024 domains
nslookup ad-ace.doubleclick.net      # → NXDOMAIN（被拦截）
nslookup www.qq.com                  # → 正常解析
```

**没有开启的**（按需自行配置）：

| 插件 | 原因 |
|---|---|
| `sqm-npu` | 与硬件 offload 互斥，开了会冲突 |
| `arpbind` | 需要手动指定 IP/MAC 绑定 |
| `ddns` | 默认是占位符（yourhost.example.com），有公网 IP 需求再配 |
| `wol` | 需要时再配 |

## 代理插件：homeproxy（sing-box）

自 **build-11** 起，固件**不再包含 OpenClash**，改用 **homeproxy**（sing-box 内核）。
更早的 build-5/8/9/10 都是 OpenClash 版，已从 Releases 删除。

| 项 | 说明 |
|---|---|
| 插件 | `luci-app-homeproxy`（ImmortalWrt 官方维护） |
| 内核 | `sing-box`（1.12.x） |
| 体积 | 插件 1.7 MB + sing-box 39 MB（OpenClash 是 22 MB + ruby/bash/unzip） |
| 订阅 | **需要 sing-box 格式**，Clash 订阅不能直接用 |

首次启动会自动清理 OpenClash 残留（`97-zte-openclash-cleanup`）：
防火墙 include、`/etc/config/openclash`、`/etc/openclash/`、启动脚本、以及
`/lib/upgrade/keep.d/luci-app-openclash`（否则以后升级还会把旧配置带回来）。

> ⚠️ OpenClash 与 homeproxy 的 DNS 劫持/透明代理规则互斥，**不能同时启用**。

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