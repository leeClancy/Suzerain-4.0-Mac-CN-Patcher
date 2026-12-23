import os, re, json, struct, argparse, collections
import UnityPy

CJK = re.compile(r"[\u4e00-\u9fff]")

FORBIDDEN_KEYS = {
    "Id", "Parent", "NameInDatabase", "Path", "StoryPacks", "IsWIP", "Notes",
    "ColourHexCode", "Color", "Position", "Size", "OutputPins", "ZIndex",
    "TechnicalName", "ConditionsString", "UserScript", "GlobalUserScript",
    "Lua", "Condition", "Instruction", "Variable", "IsEnabledVariable",
    "IsNewspaperDisabledCondition", "LocaId", "locaId", "ImagePath",
    "SoundEffect", "FlagImage", "LockedStoryPackImage", "UnlockedStoryPackImage",
    "Icon", "Prefab", "Shader", "GUID", "Tags", "AppBundle", "RootContainer",
    "AddressableLabel", "AddressableGroup", "EntityPathPrefix", "AchievementPrefix",
}

FORBIDDEN_SUFFIXES = (
    "condition", "instruction", "variable", "script", "imagepath",
    "path", "id", "guid", "audio", "music", "sfx", "url", "appid", "storeid",
)

DEFAULT_GAME_DATA = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data"
)
DEFAULT_BACKUP_ROOT = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220"
)
DEFAULT_OLD_PATCH = os.path.expanduser("~/Downloads/StandaloneOSX")
DEFAULT_OUT = os.path.expanduser("~/Downloads/Suzerain_4.0.0_Mac_CN_Patch")
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_UI_DICT = os.path.join(HERE, "ui_translations_zh_cn.json")
DEFAULT_EXTRA_ENT = os.path.join(HERE, "extra_entity_translations_zh_cn.json")
DEFAULT_EXTRA_DLG = os.path.join(HERE, "extra_dialogue_translations_zh_cn.json")

STORY_PACK_DISPLAY_ZH = {
    "StoryPack_Main": "索德兰",
    "StoryPack_Rizia": "里齐亚",
    "StoryPack_Stories_NeutralLens": "中立视角",
    "StoryPack_Galmland": "加尔姆兰",
}

STORY_PACK_SHORT_ZH = {
    "StoryPackDetails_Main": "索德兰",
    "StoryPackDetails_Rizia": "里齐亚",
    "StoryPackDetails_Stories_NeutralLens": "中立视角",
}

NEUTRAL_LENS_ZH = {
    "StoryPackTitle": "故事 DLC",
    "CountryName": "中立视角",
    "CountryNameShort": "中立视角",
    "LeaderName": "伊利亚斯·莫里斯",
    "LeaderTitle": "《中立视角》主持人",
    "LeaderDescription": (
        "伊利亚斯·莫里斯坐上了《中立视角》的主持席——这是《地缘政治》在中立城市康斯坦丁推出的全新电视节目。"
        "作为一名职业记者，如今在电视网押宝荧屏以扩大影响力的背景下，他必须直面镜头。\n\n"
        "作为各国使馆、银行与国家联盟的所在地，康斯坦丁从不缺少试图左右新闻叙事的人。"
        "面对有限的团队与每周一期的播出档期，莫里斯必须决定自己想成为什么样的记者，以及“中立”究竟价值几何。"
    ),
    "QuoteText": "“要想有说服力，我们必须令人信服；\n要想令人信服，我们必须值得信赖；\n要想值得信赖，我们必须忠于真相。”",
    "QuoteAuthor": "爱德华·R·默罗",
    "Fields": [
        {"Title": "电视网", "Value": "地缘政治"},
        {"Title": "创立时间", "Value": "1853"},
        {"Title": "所在地", "Value": "基鲁特共和国·康斯坦丁"},
        {"Title": "节目名称", "Value": "中立视角"},
        {"Title": "节目形式", "Value": "每周电视播报"},
    ],
}

CREDITS_BANNER_LINES = (
    "《宗主国》4.0.0 macOS 开源社区简体中文汉化补丁（非官方 / MIT 开源）,primary-group-title\n"
    "GitHub 开源项目地址,primary-name\n"
    "\"https://github.com/leeClancy/Suzerain-4.0-Mac-CN-Patcher\",primary-role\n"
    "旧版 3.1.0 汉化来源与致谢,primary-name\n"
    "\"百度贴吧 https://tieba.baidu.com/p/10210128341（及 @虾饺面z 分享），本项目在此基础上完成 4.0.0 适配与补全\",primary-role\n"
)

SINK_TEXT = "{0} used in NativeArray<{1}> must be unmanaged (contain no managed types)."

METADATA_UI_PAIRS = [
    ("Start Story", "开始故事"),
    ("Not Owned", "未拥有"),
    ("Purchase", "购买"),
    ("All Story Packs", "全部故事包"),
    ("Visit the store to purchase this item.", "前往商店购买此物品。"),
    ("UNKNOWN", "未知"),
    ("Unknown", "未知"),
    ("Locked", "未解锁"),
    ("OPTIONS", "选项"),
    ("Fullscreen", "全屏"),
    ("Windowed", "窗口化"),
    ("Borderless", "无边框"),
    ("On", "开"),
    ("Off", "关"),
    ("Disabled", "关闭"),
    ("Achievement Unlocked!", "成就已解锁！"),
]


def is_safe_text_key(k: str) -> bool:
    if k in FORBIDDEN_KEYS:
        return False
    low = k.lower()
    if low in (
        "description", "leaderdescription", "title", "hubtitle", "subtitle",
        "displayname", "text", "menutext", "summary", "quotetext", "quoteauthor",
        "value", "storypacktitle", "countryname", "countrynameshort",
        "leadername", "leadertitle", "charactername", "charactertitle",
    ):
        return True
    if low.endswith(FORBIDDEN_SUFFIXES):
        return False
    for bad in ("color", "colour", "icon", "image", "sprite", "prefab", "shader", "guid", "enum"):
        if bad in low:
            return False
    return True


def merge_cjk_fields(dst, src, stats, ctx=""):
    if isinstance(dst, dict) and isinstance(src, dict):
        for k, dv in dst.items():
            if not is_safe_text_key(k) or k not in src:
                continue
            sv = src[k]
            if isinstance(dv, str) and isinstance(sv, str):
                if CJK.search(sv) and not CJK.search(dv):
                    dst[k] = sv
                    stats["fields_updated"] += 1
            elif isinstance(dv, (dict, list)) and type(dv) is type(sv):
                merge_cjk_fields(dv, sv, stats, f"{ctx}.{k}")
    elif isinstance(dst, list) and isinstance(src, list):
        if len(dst) == len(src):
            for i, (dv, sv) in enumerate(zip(dst, src)):
                if isinstance(dv, str) and isinstance(sv, str):
                    if CJK.search(sv) and not CJK.search(dv):
                        dst[i] = sv
                        stats["fields_updated"] += 1
                elif isinstance(dv, (dict, list)) and type(dv) is type(sv):
                    merge_cjk_fields(dv, sv, stats, f"{ctx}[{i}]")


def set_by_dot_path(obj, path_str: str, value: str) -> bool:
    """Set a nested field using dot/bracket path like 'ReportProperties.Description' or 'DecisionProperties.Options[0].Text'."""
    tokens = []
    for part in path_str.split("."):
        m = re.match(r"^([^\[]+)((?:\[\d+\])+)$", part)
        if m:
            tokens.append(m.group(1))
            for idx_str in re.findall(r"\[(\d+)\]", m.group(2)):
                tokens.append(int(idx_str))
        else:
            tokens.append(part)
    cur = obj
    for tok in tokens[:-1]:
        if isinstance(tok, str) and isinstance(cur, dict) and tok in cur:
            cur = cur[tok]
        elif isinstance(tok, int) and isinstance(cur, list) and 0 <= tok < len(cur):
            cur = cur[tok]
        else:
            return False
    last = tokens[-1]
    if isinstance(last, str) and isinstance(cur, dict) and isinstance(cur.get(last), str):
        if not CJK.search(cur[last]):
            cur[last] = value
            return True
    elif isinstance(last, int) and isinstance(cur, list) and 0 <= last < len(cur) and isinstance(cur[last], str):
        if not CJK.search(cur[last]):
            cur[last] = value
            return True
    return False


def check_catalog_crc(game_aa, bundle_names):
    cat = open(os.path.join(game_aa, "catalog.bin"), "rb").read()
    nonzero = []
    for bn in bundle_names:
        b = bn.encode("utf-8")
        idx = cat.find(b)
        if idx == -1:
            continue
        crc_val = struct.unpack_from("<I", cat, idx - 16)[0]
        if crc_val != 0:
            nonzero.append((bn, hex(crc_val)))
    return nonzero


def resolve_src_bundle(fn, backup_osx, game_osx):
    bp = os.path.join(backup_osx, fn) if backup_osx else ""
    if bp and os.path.isfile(bp):
        return bp
    return os.path.join(game_osx, fn)


def lookup_ui(text: str, ui_dict: dict, lower_map: dict):
    if not isinstance(text, str) or not text:
        return None
    if text in ui_dict and CJK.search(ui_dict[text]):
        return ui_dict[text]
    low = text.strip().lower()
    if low in lower_map and CJK.search(lower_map[low]):
        return lower_map[low]
    return None


def patch_global_metadata(src_path: str, out_path: str) -> dict:
    """Size-preserving rewrite of IL2CPP v39 StringLiteral table in global-metadata.dat."""
    b = open(src_path, "rb").read()
    san, ver = struct.unpack_from("<II", b, 0)
    if san != 0xFAB11BAF or ver != 39:
        raise ValueError(f"Unsupported global-metadata.dat header: sanity={hex(san)} ver={ver}")
    n_triplets = 31
    words = struct.unpack_from("<%dI" % (2 + 3 * n_triplets), b, 0)
    trip = [tuple(words[2 + 3 * k : 5 + 3 * k]) for k in range(n_triplets)]
    (o0, s0, c0), (o1, s1, c1) = trip[0], trip[1]
    assert o0 == 4 * (2 + 3 * n_triplets) and o0 + s0 == o1 and s0 == 4 * c0 and c0 == c1 + 1

    offs = struct.unpack_from("<%dI" % c0, b, o0)
    lits = [b[o1 + offs[i] : o1 + offs[i + 1]] for i in range(c1)]
    where = collections.defaultdict(list)
    for i, lit in enumerate(lits):
        where[lit].append(i)

    sink_ids = where.get(SINK_TEXT.encode("utf-8"), [])
    assert len(sink_ids) == 1, f"Expected unique SINK_TEXT, got {len(sink_ids)}"
    sink_idx = sink_ids[0]

    replaced = 0
    for en, zh in METADATA_UI_PAIRS:
        ids = where.get(en.encode("utf-8"), [])
        if len(ids) == 1:
            lits[ids[0]] = zh.encode("utf-8")
            replaced += 1

    new_blob_no_sink = sum(len(x) for i, x in enumerate(lits) if i != sink_idx)
    new_sink_len = s1 - new_blob_no_sink
    orig_sink_bytes = lits[sink_idx]
    assert new_sink_len >= len(orig_sink_bytes), f"Byte overflow in metadata literal blob: need {len(orig_sink_bytes) - new_sink_len} more bytes"
    lits[sink_idx] = orig_sink_bytes + b" " * (new_sink_len - len(orig_sink_bytes))

    new_offs = [0]
    for lit in lits:
        new_offs.append(new_offs[-1] + len(lit))
    assert new_offs[-1] == s1

    new_b = bytearray(b)
    struct.pack_into("<%dI" % c0, new_b, o0, *new_offs)
    new_b[o1 : o1 + s1] = b"".join(lits)
    assert len(new_b) == len(b)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(new_b)
    return {"replaced": replaced, "spare_bytes_absorbed": new_sink_len - len(orig_sink_bytes), "size": len(new_b)}


def main():
    parser = argparse.ArgumentParser(description="Migrate & complete Suzerain 4.0.0.2.220 macOS Chinese patch")
    parser.add_argument("--old-patch", default=DEFAULT_OLD_PATCH, help="Path to 3.1.0 StandaloneOSX folder")
    parser.add_argument("--game-data", default=DEFAULT_GAME_DATA, help="Path to 4.0.0 Contents/Resources/Data folder")
    parser.add_argument("--backup", default=DEFAULT_BACKUP_ROOT, help="Path to clean 4.0.0 backup root folder")
    parser.add_argument("--out", default=DEFAULT_OUT, help="Output directory for built 4.0.0 patch")
    parser.add_argument("--ui-dict", default=DEFAULT_UI_DICT, help="Path to ui_translations_zh_cn.json")
    parser.add_argument("--extra-entities", default=DEFAULT_EXTRA_ENT, help="Path to extra_entity_translations_zh_cn.json")
    parser.add_argument("--extra-dialogues", default=DEFAULT_EXTRA_DLG, help="Path to extra_dialogue_translations_zh_cn.json")
    args = parser.parse_args()

    game_aa = os.path.join(args.game_data, "StreamingAssets", "aa")
    game_osx = os.path.join(game_aa, "StandaloneOSX")
    backup_osx = os.path.join(args.backup, "StandaloneOSX") if args.backup else ""
    out_osx = os.path.join(args.out, "StandaloneOSX")
    os.makedirs(out_osx, exist_ok=True)

    with open(args.ui_dict, encoding="utf-8") as f:
        ui_dict = json.load(f)
    lower_map = {k.strip().lower(): v for k, v in ui_dict.items() if isinstance(k, str) and isinstance(v, str)}

    extra_entities = json.load(open(args.extra_entities, encoding="utf-8")) if args.extra_entities and os.path.isfile(args.extra_entities) else {}
    extra_dialogues = json.load(open(args.extra_dialogues, encoding="utf-8")) if args.extra_dialogues and os.path.isfile(args.extra_dialogues) else {}
    print(f"Loaded extra translations: {sum(len(v) for v in extra_entities.values())} entity items, {len(extra_dialogues)} dialogue items.")

    report = {
        "database_bundle": "6a3ab0140c3b400647df52886c717f4a.bundle",
        "dialogue_fragments_matched": 0,
        "dialogue_text_translated": 0,
        "dialogue_menutext_translated": 0,
        "extra_dialogue_items_applied": 0,
        "characters_translated": 0,
        "story_packs_translated": 0,
        "entity_tables_updated": {},
        "extra_entity_fields_applied": 0,
        "war_bundles_updated": 0,
        "scene_bundles_updated": {},
        "metadata_patch": {},
        "modified_bundles": [],
    }

    # =========================================================
    # PART 1: Load 3.1.0 Database (Dialogues + Actors)
    # =========================================================
    print("[1/5] Loading 3.1.0 database_assets_all...")
    db3_path = os.path.join(args.old_patch, "database_assets_all_65d8a7c2a9a5b2c3198200d341048c34.bundle")
    env_db3 = UnityPy.load(open(db3_path, "rb").read())
    tr_db3 = next(o.read_typetree() for o in env_db3.objects if o.type.name == "MonoBehaviour")

    frag_trans = {}
    for conv in tr_db3.get("conversations", []):
        for entry in conv.get("dialogueEntries", []):
            ef = {f["title"]: f["value"] for f in entry.get("fields", [])}
            aid = ef.get("Articy Id")
            if not aid:
                continue
            dt = ef.get("en", "")
            mt = ef.get("Menu Text en", "")
            if CJK.search(dt) or CJK.search(mt):
                frag_trans[aid] = (dt, mt)

    actor_trans = {}
    for act in tr_db3.get("actors", []):
        af = {f["title"]: f["value"] for f in act.get("fields", [])}
        aid = af.get("Articy Id")
        if aid:
            actor_trans[aid] = (af.get("CharacterName en", ""), af.get("CharacterTitle en", ""))

    # =========================================================
    # PART 2: Load 3.1.0 EntityTextAssets
    # =========================================================
    print("[2/5] Loading 3.1.0 entitytextassets...")
    ent3_path = os.path.join(args.old_patch, "defaultlocalgroup_assets_assets_database_entitytextassets.asset_9910894ecfe017d5a631424836d26757.bundle")
    env_ent3 = UnityPy.load(open(ent3_path, "rb").read())
    mb_ent3 = next(o.read_typetree() for o in env_ent3.objects if o.type.name == "MonoBehaviour")

    ent3_by_name = {}
    map_token_items3 = {}
    story_pack_items3 = {}
    for k, v in mb_ent3.items():
        if isinstance(v, str) and k.endswith("Json") and CJK.search(v):
            j = json.loads(v)
            items = j.get("items", [])
            if k in ("CityTokensDataJson", "CountryTokensDataJson", "EventTokensDataJson"):
                for it in items:
                    if isinstance(it, dict) and "Id" in it:
                        map_token_items3[it["Id"]] = it
            elif k == "StoryPackDataJson":
                for it in items:
                    if isinstance(it, dict) and "Id" in it:
                        story_pack_items3[it["Id"]] = it
            else:
                ent3_by_name[k] = {it["Id"]: it for it in items if isinstance(it, dict) and "Id" in it}

    # =========================================================
    # PART 3: Patch 4.0 Database Bundle (6a3ab014...)
    # =========================================================
    db4_name = "6a3ab0140c3b400647df52886c717f4a.bundle"
    print(f"[3/5] Patching 4.0 database bundle ({db4_name})...")
    env_db4 = UnityPy.load(open(resolve_src_bundle(db4_name, backup_osx, game_osx), "rb").read())

    ta_names4 = {obj.read().m_Name for obj in env_db4.objects if obj.type.name == "TextAsset"}
    mb_to_ta4 = {}
    for k in ent3_by_name:
        base = k[:-4]
        if base in ta_names4:
            mb_to_ta4[base] = ent3_by_name[k]
        else:
            for cand in (
                base.replace("iesData", "yData"),
                base.replace("sData", "Data"),
                base.replace("PanelsData", "PanelData"),
                base.replace("EntriesData", "EntryData"),
            ):
                if cand in ta_names4:
                    mb_to_ta4[cand] = ent3_by_name[k]
                    break

    for obj in env_db4.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        nm = d.m_Name
        sc = d.m_Script.decode("utf-8", "ignore") if isinstance(d.m_Script, bytes) else d.m_Script
        modified_ta = False

        if nm == "FlowDialogueFragmentData":
            j4 = json.loads(sc)
            for item in j4.get("items", []):
                aid = item.get("Id")
                if aid in frag_trans:
                    report["dialogue_fragments_matched"] += 1
                    dt, mt = frag_trans[aid]
                    if CJK.search(dt):
                        item["Text"] = dt
                        report["dialogue_text_translated"] += 1
                    if CJK.search(mt):
                        item["MenuText"] = mt
                        report["dialogue_menutext_translated"] += 1
                if aid in extra_dialogues:
                    ex = extra_dialogues[aid]
                    applied = False
                    if "Text" in ex and isinstance(item.get("Text"), str) and not CJK.search(item["Text"]) and CJK.search(ex["Text"]):
                        item["Text"] = ex["Text"]
                        report["dialogue_text_translated"] += 1
                        applied = True
                    if "MenuText" in ex and isinstance(item.get("MenuText"), str) and not CJK.search(item["MenuText"]) and CJK.search(ex["MenuText"]):
                        item["MenuText"] = ex["MenuText"]
                        report["dialogue_menutext_translated"] += 1
                        applied = True
                    if applied:
                        report["extra_dialogue_items_applied"] += 1
            modified_ta = True

        elif nm == "CharacterData":
            j4 = json.loads(sc)
            for item in j4.get("items", []):
                aid = item.get("Id")
                if aid in actor_trans:
                    cname, ctitle = actor_trans[aid]
                    props = item.get("CharacterProperties", {})
                    changed = False
                    if CJK.search(cname) and isinstance(props.get("CharacterName"), str):
                        props["CharacterName"] = cname
                        changed = True
                    if CJK.search(ctitle) and isinstance(props.get("CharacterTitle"), str):
                        props["CharacterTitle"] = ctitle
                        changed = True
                    if changed:
                        report["characters_translated"] += 1
            modified_ta = True

        elif nm == "_StoryPacks":
            j4 = json.loads(sc)
            for item in j4.get("items", []):
                ndb = item.get("NameInDatabase")
                if ndb in STORY_PACK_DISPLAY_ZH:
                    item["DisplayName"] = STORY_PACK_DISPLAY_ZH[ndb]
                    report["story_packs_translated"] += 1
            modified_ta = True

        elif nm == "StoryPackDetails":
            j4 = json.loads(sc)
            stats = {"items_matched": 0, "fields_updated": 0}
            for item in j4.get("items", []):
                aid = item.get("Id")
                ndb = item.get("NameInDatabase", "")
                if aid in story_pack_items3:
                    stats["items_matched"] += 1
                    merge_cjk_fields(item, story_pack_items3[aid], stats, nm)
                props = item.get("StoryPackProperties", {})
                if ndb in STORY_PACK_SHORT_ZH:
                    props["CountryNameShort"] = STORY_PACK_SHORT_ZH[ndb]
                    stats["fields_updated"] += 1
                if ndb == "StoryPackDetails_Stories_NeutralLens":
                    stats["items_matched"] += 1
                    for fk, fv in NEUTRAL_LENS_ZH.items():
                        props[fk] = fv
                        stats["fields_updated"] += 1
            report["entity_tables_updated"][nm] = stats
            modified_ta = True

        elif nm == "MapTokenData":
            j4 = json.loads(sc)
            stats = {"items_matched": 0, "fields_updated": 0}
            for item in j4.get("items", []):
                aid = item.get("Id")
                if aid in map_token_items3:
                    stats["items_matched"] += 1
                    src_it = map_token_items3[aid]
                    merge_cjk_fields(item, src_it, stats, nm)
                    dst_props = item.get("MapTokenProperties")
                    if isinstance(dst_props, dict):
                        for sk in ("CityTokenProperties", "CountryTokenProperties", "EventTokenProperties"):
                            if isinstance(src_it.get(sk), dict):
                                merge_cjk_fields(dst_props, src_it[sk], stats, f"{nm}.MapTokenProperties")
            if stats["fields_updated"] > 0:
                report["entity_tables_updated"][nm] = stats
                modified_ta = True

        elif nm in mb_to_ta4:
            src_map = mb_to_ta4[nm]
            j4 = json.loads(sc)
            stats = {"items_matched": 0, "fields_updated": 0}
            for item in j4.get("items", []):
                aid = item.get("Id")
                if aid in src_map:
                    stats["items_matched"] += 1
                    merge_cjk_fields(item, src_map[aid], stats, nm)
            if stats["fields_updated"] > 0:
                report["entity_tables_updated"][nm] = stats
                modified_ta = True

        # Apply extra incremental entity translations for this table (if any)
        if nm in extra_entities:
            if not modified_ta:
                j4 = json.loads(sc)
            ex_map = extra_entities[nm]
            ex_cnt = 0
            for idx, item in enumerate(j4.get("items", [])):
                if not isinstance(item, dict):
                    continue
                tid = item.get("Id") or item.get("NameInDatabase") or f"idx_{idx}"
                if tid in ex_map:
                    for fp, zh_val in ex_map[tid].items():
                        if isinstance(zh_val, str) and CJK.search(zh_val):
                            if set_by_dot_path(item, fp, zh_val):
                                ex_cnt += 1
            if ex_cnt > 0:
                report["extra_entity_fields_applied"] += ex_cnt
                modified_ta = True

        if modified_ta:
            d.m_Script = json.dumps(j4, ensure_ascii=False)
            d.save()

    out_db4 = os.path.join(out_osx, db4_name)
    with open(out_db4, "wb") as f:
        f.write(env_db4.file.save(packer="lz4"))
    report["modified_bundles"].append(db4_name)
    print(f"  Saved {db4_name}: {os.path.getsize(out_db4)} bytes")

    # =========================================================
    # PART 4: Patch 4.0 War Asset Bundles & all 4 Scene UI + Credits
    # =========================================================
    print("[4/5] Patching War bundles & 4 Scene UI + Credits bundles...")
    war3_path = os.path.join(args.old_patch, "addressableassets_assets_assets_addressableassets_war_8ac244cf736a680ca8e332b79d8e177e.bundle")
    env_war3 = UnityPy.load(open(war3_path, "rb").read())
    war_trans = {}
    for obj in env_war3.objects:
        if obj.type.name == "MonoBehaviour":
            tr = obj.read_typetree()
            if "unitName" in tr and (CJK.search(str(tr.get("unitName", ""))) or CJK.search(str(tr.get("unitDescription", "")))):
                war_trans[tr["m_Name"]] = (tr.get("unitName", ""), tr.get("unitDescription", ""))

    for fn in sorted(os.listdir(game_osx)):
        if not fn.endswith(".bundle"):
            continue
        p = resolve_src_bundle(fn, backup_osx, game_osx)
        if os.path.getsize(p) > 2_000_000:
            continue
        env = UnityPy.load(open(p, "rb").read())
        cnames = list(env.container.keys())
        if not any("Addressable Assets/War/" in c for c in cnames):
            continue
        changed = False
        for obj in env.objects:
            if obj.type.name == "MonoBehaviour":
                tr = obj.read_typetree()
                nm = tr.get("m_Name", "")
                if nm in war_trans:
                    un, ud = war_trans[nm]
                    if CJK.search(un):
                        tr["unitName"] = un
                        changed = True
                    if CJK.search(ud):
                        tr["unitDescription"] = ud
                        changed = True
                    if changed:
                        obj.save_typetree(tr)
        if changed:
            out_p = os.path.join(out_osx, fn)
            with open(out_p, "wb") as f:
                f.write(env.file.save(packer="lz4"))
            report["war_bundles_updated"] += 1
            report["modified_bundles"].append(fn)

    scenes4 = [
        ("6aee6a9eec03342dfb050ed711e9b51d.bundle", "MainMenu"),
        ("4182ee87c6a5799edf19c65b8e9703b3.bundle", "Sordland"),
        ("307d8cd378e8efa2bf43adab95b1b26d.bundle", "Rizia"),
        ("1dcfc8bb8912ef9c5b8a12bf9fdaba93.bundle", "Stories_NeutralLens"),
    ]

    for s4_fn, sname in scenes4:
        e4 = UnityPy.load(open(resolve_src_bundle(s4_fn, backup_osx, game_osx), "rb").read())
        loca_cnt = 0
        linked_tmp_cnt = 0
        static_tmp_cnt = 0
        credits_cnt = 0
        linked_tmp_pids = {}

        for o in e4.objects:
            if o.type.name == "TextAsset":
                d = o.read()
                if d.m_Name in ("Credits_Sordland", "Credits_Rizia", "Credits_NeutralLens"):
                    sc = d.m_Script.decode("utf-8", "ignore") if isinstance(d.m_Script, bytes) else d.m_Script
                    if "leeClancy/Suzerain-4.0-Mac-CN-Patcher" not in sc and sc.startswith("Text,Type"):
                        nl = "\r\n" if "\r\n" in sc[:20] else "\n"
                        hdr, rest = sc.split("\n", 1)
                        banner = CREDITS_BANNER_LINES.replace("\n", nl)
                        d.m_Script = hdr + "\n" + banner + rest
                        d.save()
                        credits_cnt += 1
            elif o.type.name == "MonoBehaviour":
                tr = o.read_typetree()
                if "locaId" in tr:
                    zh = lookup_ui(tr.get("locaId", ""), ui_dict, lower_map)
                    if zh:
                        tr["locaId"] = zh
                        o.save_typetree(tr)
                        loca_cnt += 1
                        tmp_ref = tr.get("textMeshProUGUI", {})
                        if isinstance(tmp_ref, dict) and tmp_ref.get("m_FileID", 0) == 0:
                            tpid = tmp_ref.get("m_PathID", 0)
                            if tpid:
                                linked_tmp_pids[tpid] = zh

        for o in e4.objects:
            if o.type.name != "MonoBehaviour":
                continue
            if o.path_id in linked_tmp_pids:
                tr = o.read_typetree()
                if "m_text" in tr:
                    tr["m_text"] = linked_tmp_pids[o.path_id]
                    o.save_typetree(tr)
                    linked_tmp_cnt += 1
                continue
            tr = o.read_typetree()
            if "m_text" in tr:
                zh = lookup_ui(tr.get("m_text", ""), ui_dict, lower_map)
                if zh:
                    tr["m_text"] = zh
                    o.save_typetree(tr)
                    static_tmp_cnt += 1

        if loca_cnt > 0 or static_tmp_cnt > 0 or credits_cnt > 0:
            out_s = os.path.join(out_osx, s4_fn)
            with open(out_s, "wb") as f:
                f.write(e4.file.save(packer="lz4"))
            report["scene_bundles_updated"][sname] = {
                "locaId_updated": loca_cnt,
                "linked_TMP_updated": linked_tmp_cnt,
                "static_TMP_updated": static_tmp_cnt,
                "credits_patched": credits_cnt,
            }
            report["modified_bundles"].append(s4_fn)

    # =========================================================
    # PART 5: Patch global-metadata.dat (IL2CPP v39 UI Literals)
    # =========================================================
    print("[5/5] Patching global-metadata.dat (IL2CPP v39 UI Literals)...")
    backup_meta = os.path.join(args.backup, "Metadata", "global-metadata.dat") if args.backup else ""
    src_meta = backup_meta if (backup_meta and os.path.isfile(backup_meta)) else os.path.join(args.game_data, "il2cpp_data", "Metadata", "global-metadata.dat")
    out_meta = os.path.join(args.out, "Metadata", "global-metadata.dat")
    report["metadata_patch"] = patch_global_metadata(src_meta, out_meta)

    nonzero_crc = check_catalog_crc(game_aa, report["modified_bundles"])
    report["nonzero_crc"] = nonzero_crc

    with open(os.path.join(args.out, "build_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n=== BUILD COMPLETE ===")
    print(f"Modified bundles: {len(report['modified_bundles'])}")
    print(f"Dialogue fragments: matched_310={report['dialogue_fragments_matched']}, extra_applied={report['extra_dialogue_items_applied']}, total_Text={report['dialogue_text_translated']}, total_MenuText={report['dialogue_menutext_translated']}")
    print(f"Characters translated: {report['characters_translated']}, StoryPacks: {report['story_packs_translated']}")
    print(f"Entity tables updated (3.1.0): {len(report['entity_tables_updated'])} tables ({sum(v['fields_updated'] for v in report['entity_tables_updated'].values())} fields); Extra entity fields applied: {report['extra_entity_fields_applied']}")
    print(f"War bundles updated: {report['war_bundles_updated']}")
    print(f"Scene UI & Credits updated: {report['scene_bundles_updated']}")
    print(f"Metadata patch: {report['metadata_patch']}")
    print(f"Non-zero CRC in catalog.bin: {nonzero_crc}")


if __name__ == "__main__":
    main()
