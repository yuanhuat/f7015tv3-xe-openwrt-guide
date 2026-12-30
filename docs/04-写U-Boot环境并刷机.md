# 04 写 U-Boot 环境并刷机

## 1. 打开写入开关

```sh
echo 2 > /proc/zteinfo/factory/factorymode
mount -o remount,rw /userconfig
touch /userconfig/nanddebug
```

## 2. 生成新 env

用 `scripts/make_env.py`，从原厂 env 备份生成。需要修改：

| 变量 | 新值 |
|---|---|
| `mtdparts` | ZWRT 布局（u-boot/others/parameter tags/kernel 16M/ubi 230M） |
| `bootcmd` | 三级启动链 |
| `serverip` | 电脑 IP |
| `bootdelay` | 2 |
| `initrd_high` | 0x8f800000 |

```text
bootcmd=mtd read kernel 0x88000000; bootm 0x88000000#config-1; tftpboot 0x88000000 test.itb; bootm 0x88000000#config-1; zxboot
```

其余变量（`bootargs`、`ethaddr`、`ipaddr`、`mtdids`）保持原厂值。

## 3. 写入 env

```sh
tftp -g -r env_new.bin -l /tmp/env_new.bin <电脑IP> 6900
nand kerase /dev/mtd1 0x280000 0x20000
nand kwrite /dev/mtd1 0x280000 0x20000 /tmp/env_new.bin
nand kread /dev/mtd1 0x280000 0x20000 /tmp/env_chk.bin
md5sum /tmp/env_chk.bin      # 必须与 env_new.bin 一致
```

## 4. 清理

```sh
rm /userconfig/nanddebug
echo 0 > /proc/zteinfo/factory/factorymode
```

## 5. 重启进内存版

```sh
sync
echo b > /proc/sysrq-trigger
```

> 原厂 `reboot` 可能被补丁拦截，用 sysrq。

U-Boot 会尝试从 flash 读 kernel（此时是原厂数据，起不来），然后 TFTP 拉 `test.itb` 进内存版。

## 6. 内存版里固化

```sh
# 上传正式固件
scp fw.bin root@192.168.1.1:/tmp/fw.bin
sysupgrade -T /tmp/fw.bin     # 测试
sysupgrade -n /tmp/fw.bin     # 固化
```

重启后从 flash 启动，不再依赖 TFTP。
