import os, re
import UnityPy

GAME_OSX = os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data/StreamingAssets/aa/StandaloneOSX")
BACKUP_OSX = os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220/StandaloneOSX")
PATCH_OSX = "/Users/kapibala/Downloads/Suzerain_4.0.0_Mac_CN_Patch/StandaloneOSX"
CJK = re.compile(r"[\u4e00-\u9fff]")

patch_files = sorted(f for f in os.listdir(PATCH_OSX) if f.endswith(".bundle"))
assert len(patch_files) == 27, f"Expected 27 patch files, got {len(patch_files)}"

errors = []
cjk_verified = 0
for fn in patch_files:
    gp = os.path.join(GAME_OSX, fn)
    bp = os.path.join(BACKUP_OSX, fn)
    pp = os.path.join(PATCH_OSX, fn)
    if not os.path.isfile(bp):
        errors.append(f"Missing backup: {fn}")
        continue
    if os.path.getsize(gp) != os.path.getsize(pp):
        errors.append(f"Size mismatch installed vs patch: {fn}")
        continue
    try:
        env_g = UnityPy.load(open(gp, "rb").read())
        env_b = UnityPy.load(open(bp, "rb").read())
        if len(env_g.objects) != len(env_b.objects):
            errors.append(f"Object count mismatch in {fn}: {len(env_g.objects)} vs {len(env_b.objects)}")
            continue
        has_cjk = False
        for obj in env_g.objects:
            if obj.type.name == "TextAsset":
                d = obj.read()
                sc = d.m_Script.decode("utf-8", "ignore") if isinstance(d.m_Script, bytes) else d.m_Script
                if CJK.search(sc):
                    has_cjk = True
                    break
            elif obj.type.name == "MonoBehaviour":
                tr = obj.read_typetree()
                if any(isinstance(v, str) and CJK.search(v) for v in tr.values()):
                    has_cjk = True
                    break
        if has_cjk:
            cjk_verified += 1
        else:
            errors.append(f"No CJK found in {fn}")
    except Exception as e:
        errors.append(f"Load error {fn}: {e}")

# Special check for MainMenu core locaIds
mm_path = os.path.join(GAME_OSX, "6aee6a9eec03342dfb050ed711e9b51d.bundle")
env_mm = UnityPy.load(open(mm_path, "rb").read())
locas_mm = set()
for o in env_mm.objects:
    if o.type.name == "MonoBehaviour":
        tr = o.read_typetree()
        if "locaId" in tr and isinstance(tr["locaId"], str):
            locas_mm.add(tr["locaId"])

expected_mm = ["新游戏", "加载游戏", "继续", "设置", "制作人员", "退出", "铁人模式"]
missing_mm = [k for k in expected_mm if k not in locas_mm]
if missing_mm:
    errors.append(f"MainMenu missing expected Chinese locaIds: {missing_mm}")

print(f"Verified {len(patch_files)} bundles: cjk_verified={cjk_verified}, MainMenu_core_ok={not missing_mm}, errors={len(errors)}")
for e in errors:
    print("  ERR:", e)
assert not errors, "Verification failed!"
