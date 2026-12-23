import os, re, json, struct
import UnityPy

GAME_DATA = os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data")
GAME_OSX = os.path.join(GAME_DATA, "StreamingAssets/aa/StandaloneOSX")
GAME_META = os.path.join(GAME_DATA, "il2cpp_data/Metadata/global-metadata.dat")
BACKUP_ROOT = os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220")
BACKUP_OSX = os.path.join(BACKUP_ROOT, "StandaloneOSX")
BACKUP_META = os.path.join(BACKUP_ROOT, "Metadata/global-metadata.dat")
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

# 1. Special check for MainMenu core locaIds & Credits open-source attribution
mm_path = os.path.join(GAME_OSX, "6aee6a9eec03342dfb050ed711e9b51d.bundle")
env_mm = UnityPy.load(open(mm_path, "rb").read())
locas_mm = set()
credits_ok = False
for o in env_mm.objects:
    if o.type.name == "MonoBehaviour":
        tr = o.read_typetree()
        if "locaId" in tr and isinstance(tr["locaId"], str):
            locas_mm.add(tr["locaId"])
    elif o.type.name == "TextAsset":
        d = o.read()
        if d.m_Name == "Credits_Sordland":
            sc = d.m_Script.decode("utf-8", "ignore") if isinstance(d.m_Script, bytes) else d.m_Script
            if "leeClancy/Suzerain-4.0-Mac-CN-Patcher" in sc:
                credits_ok = True

expected_mm = ["新游戏", "加载游戏", "继续", "设置", "制作人员", "退出", "铁人模式", "开始故事"]
missing_mm = [k for k in expected_mm if k not in locas_mm]
if missing_mm:
    errors.append(f"MainMenu missing expected Chinese locaIds: {missing_mm}")
if not credits_ok:
    errors.append("Credits_Sordland missing open-source attribution URL")

# 2. Coverage check on key tables in 6a3ab014...bundle
db_path = os.path.join(GAME_OSX, "6a3ab0140c3b400647df52886c717f4a.bundle")
env_db = UnityPy.load(open(db_path, "rb").read())
check_tables = [
    "JournalEntryData", "MapTokenData", "StoryPackDetails", "_StoryPacks",
    "TimelineElementData", "BillData", "NewsData", "ReportData",
    "DecisionData", "CodexEntryData", "FlowDialogueFragmentData",
]
cov = {}
for o in env_db.objects:
    if o.type.name == "TextAsset":
        d = o.read()
        if d.m_Name in check_tables:
            sc = d.m_Script.decode("utf-8", "ignore") if isinstance(d.m_Script, bytes) else d.m_Script
            items = json.loads(sc).get("items", [])
            cjk_n = sum(1 for x in items if CJK.search(json.dumps(x, ensure_ascii=False)))
            cov[d.m_Name] = (cjk_n, len(items))

print("Key table coverage:")
for t in check_tables:
    c, tot = cov.get(t, (0, 0))
    pct = c * 100 / tot if tot else 0
    print(f"  {t:28s}: {c:6d}/{tot:6d} ({pct:5.1f}%)")
    if pct < 90.0:
        errors.append(f"Table {t} coverage {pct:.1f}% < 90%!")

# 3. Verify global-metadata.dat
if not os.path.isfile(BACKUP_META):
    errors.append("Missing backup global-metadata.dat")
else:
    bm = open(BACKUP_META, "rb").read()
    gm = open(GAME_META, "rb").read()
    if len(bm) != len(gm):
        errors.append(f"global-metadata.dat size mismatch: {len(gm)} vs {len(bm)}")
    else:
        san, ver = struct.unpack_from("<II", gm, 0)
        words = struct.unpack_from("<%dI" % (2 + 3 * 31), gm, 0)
        o0, s0, c0 = words[2], words[3], words[4]
        o1, s1, c1 = words[5], words[6], words[7]
        offs = struct.unpack_from("<%dI" % c0, gm, o0)
        assert san == 0xFAB11BAF and ver == 39 and offs[0] == 0 and offs[-1] == s1
        assert all(a <= b for a, b in zip(offs, offs[1:]))
        blob = gm[o1 : o1 + s1]
        for expected_zh in ("开始故事", "未拥有", "前往商店购买此物品。", "全屏", "窗口化", "无边框"):
            if expected_zh.encode("utf-8") not in blob:
                errors.append(f"global-metadata.dat missing {expected_zh}")

print(f"Verified {len(patch_files)} bundles: cjk_verified={cjk_verified}, MainMenu_core_ok={not missing_mm}, credits_ok={credits_ok}, errors={len(errors)}")
for e in errors:
    print("  ERR:", e)
assert not errors, "Verification failed!"
