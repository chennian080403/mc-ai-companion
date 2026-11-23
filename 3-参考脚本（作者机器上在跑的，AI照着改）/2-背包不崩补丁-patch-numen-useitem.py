#!/usr/bin/env python3
"""给 Numen 打「同伴右键背包不崩」补丁。Numen 升级后重跑一次。

根因：numen.use.item 声明只会返回「点击结果」(Clicks$Clicked)，但右键背包会弹出界面(Window)，
Numen 把界面当点击结果去读，游戏崩溃。
修法：把这个函数的返回类型签名放宽成 Clicks$Pressed（Window 或 Clicked 都行），和开箱子的写法一致。
只改 UseApi.class 里一段等长字节，别的不动。

用法：
  python3 -I patch-numen-useitem.py            # 自动找 mods/ 里的 numen-forge-*-all.jar，先备份原版再打
  python3 -I patch-numen-useitem.py --check    # 只看打没打过，不改
退出码：0 = 打好了或本来就打过；1 = 找不到要改的那段（Numen 改版了，要重新看反编译）
"""
import glob
import hashlib
import os
import shutil
import sys
import zipfile

MC = os.path.expanduser("~/Library/Application Support/minecraft")
BACKUP_DIR = os.path.join(MC, "numen-原版jar备份")
CLASS = "com/dwinovo/numen/core/tools/interact/UseApi.class"
OLD = b"UseApi$Press;)Lcom/dwinovo/numen/sdk/Pending<Lcom/dwinovo/numen/core/tools/Clicks$Clicked;>;"
NEW = OLD.replace(b"Clicks$Clicked;>;", b"Clicks$Pressed;>;")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def state(jar):
    data = zipfile.ZipFile(jar).read(CLASS)
    return data.count(OLD), data.count(NEW)


def main():
    check_only = "--check" in sys.argv
    jars = glob.glob(os.path.join(MC, "mods", "numen-forge-*-all.jar"))
    if len(jars) != 1:
        print(f"✗ mods/ 里 numen-forge-*-all.jar 应该正好一个，实际 {len(jars)} 个")
        return 1
    jar = jars[0]
    n_old, n_new = state(jar)
    if n_new == 1 and n_old == 0:
        print(f"✓ 已打过补丁：{os.path.basename(jar)}（sha256 {sha(jar)}）")
        return 0
    if n_old != 1:
        print(f"✗ 找不到要改的那段（旧 {n_old} 处 / 新 {n_new} 处）。Numen 改版了，先反编译 UseApi 看 item() 的签名。")
        return 1
    if check_only:
        print(f"✗ 还没打补丁：{os.path.basename(jar)}（sha256 {sha(jar)}）")
        return 1

    os.makedirs(BACKUP_DIR, exist_ok=True)
    keep = os.path.join(BACKUP_DIR, os.path.basename(jar))
    if not os.path.exists(keep) or sha(keep) != sha(jar):
        shutil.copy2(jar, keep)
        print(f"原版已备份：{keep}（sha256 {sha(keep)}）")

    tmp = jar + ".patching"
    src = zipfile.ZipFile(jar)
    with zipfile.ZipFile(tmp, "w") as out:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == CLASS:
                data = data.replace(OLD, NEW)
            out.writestr(info, data, compress_type=info.compress_type)
    src.close()
    if state(tmp) != (0, 1):
        os.remove(tmp)
        print("✗ 打完自检没过，原文件没动")
        return 1
    os.replace(tmp, jar)
    print(f"✓ 补丁打好：{os.path.basename(jar)}（sha256 {sha(jar)}），重开游戏生效")
    return 0


if __name__ == "__main__":
    sys.exit(main())
