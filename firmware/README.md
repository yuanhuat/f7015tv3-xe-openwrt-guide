# 固件说明

这些固件是为了防止上游仓库消失而备份的副本，**来源与校验值均已核对**。

## 文件

| 文件 | 用途 | 来源 | 大小 |
|---|---|---|---|
| `zwrt-f7015tv3-openclash-myos-v4.6-sysupgrade.bin` | **正式固件**，sysupgrade 用 | [zxl8888888888/zte-7015tv3 v4.6](https://github.com/zxl8888888888/zte-7015tv3/releases/tag/v4.6) | 27,197,708 |
| `zwrt-zte-zx279133-zte_f7015tv3-squashfs-sysupgrade.bin` | 官方 ZWRT 标准版（自编译） | 上游 [fxfall/ZWRT](https://github.com/fxfall/ZWRT) @ 357a899 | 16,691,477 |
| `F7015TV3-initramfs.itb` | 内存版，**只能 TFTP 引导** | 社区网盘（f78fk 博客） | 15,661,572 |

## SHA256

见 `SHA256SUMS`。

```bash
sha256sum -c SHA256SUMS
```

## 重要警告

- **`initramfs.itb` 只能通过 TFTP / U-Boot 引导到内存**，绝不能当 sysupgrade 包刷，会丢 UBI rootfs 卷导致内核 panic
- 正式固件用 `sysupgrade -n` 刷
- 刷前务必完整备份全部分区

## 关于来源

这些是第三方 / 社区构建的固件，不是官方发行版。
刷机前请自行确认与你的机型、硬件版本匹配。
