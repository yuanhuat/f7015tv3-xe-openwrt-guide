# 05 原厂配置解密与 VLAN

## 为什么需要

宽带 VLAN 因线路而异。猜 VLAN 是浪费时间的最大来源。
原厂配置里有准确的 VLAN。

## 步骤

### 1. 从备份提取 db_user_cfg.xml

`mtd5 usercfg` 是 jffs2 镜像，`db_user_cfg.xml` 是加密的 DB 容器。

用 `scripts/jffs2_extract.py` 从备份提取。

注意 jffs2 的 CRC 算法是：

```python
(zlib.crc32(data, 0xffffffff) ^ 0xffffffff) & 0xffffffff
```

### 2. 提取 paramtag

`paramtag` 在 `parameter tags`（mtd3）里，同样从备份提取。
里面有 INDIVKEY，用来派生 user key。

### 3. 解密

用 [OpticalNetworkTerminal/zte-cfgs](https://github.com/OpticalNetworkTerminal/zte-cfgs)：

```bash
pip install zte-cfgs
zte-cfgs keys paramtag
zte-cfgs unpack db_user_cfg.xml --profile user -o out.xml
```

### 4. 找 VLAN

在解密后的 XML 里找 `WANC` 表：

```text
WANCName = "2_INTERNET_B_VID_41"  -> VLANID = 41
```

**这就是宽带 VLAN。**

## 本机实测

| WAN | VLAN | 用途 |
|---|---|---|
| 1_TR069_R_VID_46 | 46 | TR069 管理 |
| 2_INTERNET_B_VID_41 | 41 | 宽带上网 |
