import os, re, json, struct, argparse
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

DEFAULT_GAME_AA = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Suzerain/SuzerainMac.app/Contents/Resources/Data/StreamingAssets/aa"
)
DEFAULT_BACKUP_OSX = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Suzerain/_patch_backup_4.0.0.2.220/StandaloneOSX"
)
DEFAULT_OLD_PATCH = os.path.expanduser("~/Downloads/StandaloneOSX")
DEFAULT_OUT = os.path.expanduser("~/Downloads/Suzerain_4.0.0_Mac_CN_Patch")
DEFAULT_UI_DICT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_translations_zh_cn.json")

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
    """Recursively copy CJK string values from src to dst where keys & structure match safely."""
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
    """Prefer clean original bundle from backup_osx if present, else game_osx."""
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


def main():
    parser = argparse.ArgumentParser(description="Migrate Suzerain 3.1.0 macOS Chinese patch to 4.0.0.2.220")
    parser.add_argument("--old-patch", default=DEFAULT_OLD_PATCH, help="Path to 3.1.0 StandaloneOSX folder")
    parser.add_argument("--game-aa", default=DEFAULT_GAME_AA, help="Path to 4.0.0 StreamingAssets/aa folder")
    parser.add_argument("--backup", default=DEFAULT_BACKUP_OSX, help="Path to clean 4.0.0 backup StandaloneOSX folder")
    parser.add_argument("--out", default=DEFAULT_OUT, help="Output directory for built 4.0.0 patch")
    parser.add_argument("--ui-dict", default=DEFAULT_UI_DICT, help="Path to ui_translations_zh_cn.json")
    args = parser.parse_args()

    game_osx = os.path.join(args.game_aa, "StandaloneOSX")
    out_osx = os.path.join(args.out, "StandaloneOSX")
    os.makedirs(out_osx, exist_ok=True)

    with open(args.ui_dict, encoding="utf-8") as f:
        ui_dict = json.load(f)
    lower_map = {k.strip().lower(): v for k, v in ui_dict.items() if isinstance(k, str) and isinstance(v, str)}

    report = {
        "database_bundle": "6a3ab0140c3b400647df52886c717f4a.bundle",
        "dialogue_fragments_matched": 0,
        "dialogue_text_translated": 0,
        "dialogue_menutext_translated": 0,
        "characters_translated": 0,
        "story_packs_translated": 0,
        "entity_tables_updated": {},
        "war_bundles_updated": 0,
        "scene_bundles_updated": {},
        "modified_bundles": [],
    }

    # =========================================================
    # PART 1: Load 3.1.0 Database (Dialogues + Actors)
    # =========================================================
    print("[1/4] Loading 3.1.0 database_assets_all...")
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

    print(f"  Extracted {len(frag_trans)} translated dialogue fragments, {len(actor_trans)} actors.")

    # =========================================================
    # PART 2: Load 3.1.0 EntityTextAssets
    # =========================================================
    print("[2/4] Loading 3.1.0 entitytextassets...")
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
    print(f"[3/4] Patching 4.0 database bundle ({db4_name})...")
    env_db4 = UnityPy.load(open(resolve_src_bundle(db4_name, args.backup, game_osx), "rb").read())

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
            d.m_Script = json.dumps(j4, ensure_ascii=False)
            d.save()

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
            d.m_Script = json.dumps(j4, ensure_ascii=False)
            d.save()

        elif nm == "_StoryPacks":
            j4 = json.loads(sc)
            for item in j4.get("items", []):
                ndb = item.get("NameInDatabase")
                if ndb in STORY_PACK_DISPLAY_ZH:
                    item["DisplayName"] = STORY_PACK_DISPLAY_ZH[ndb]
                    report["story_packs_translated"] += 1
            d.m_Script = json.dumps(j4, ensure_ascii=False)
            d.save()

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
            d.m_Script = json.dumps(j4, ensure_ascii=False)
            d.save()

        elif nm == "MapTokenData":
            j4 = json.loads(sc)
            stats = {"items_matched": 0, "fields_updated": 0}
            for item in j4.get("items", []):
                aid = item.get("Id")
                if aid in map_token_items3:
                    stats["items_matched"] += 1
                    src_it = map_token_items3[aid]
                    merge_cjk_fields(item, src_it, stats, nm)
                    # Map 3.1.0 City/Country/EventTokenProperties -> 4.0 MapTokenProperties
                    dst_props = item.get("MapTokenProperties")
                    if isinstance(dst_props, dict):
                        for sk in ("CityTokenProperties", "CountryTokenProperties", "EventTokenProperties"):
                            if isinstance(src_it.get(sk), dict):
                                merge_cjk_fields(dst_props, src_it[sk], stats, f"{nm}.MapTokenProperties")
            if stats["fields_updated"] > 0:
                report["entity_tables_updated"][nm] = stats
                d.m_Script = json.dumps(j4, ensure_ascii=False)
                d.save()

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
                d.m_Script = json.dumps(j4, ensure_ascii=False)
                d.save()

    out_db4 = os.path.join(out_osx, db4_name)
    with open(out_db4, "wb") as f:
        f.write(env_db4.file.save(packer="lz4"))
    report["modified_bundles"].append(db4_name)
    print(f"  Saved {db4_name}: {os.path.getsize(out_db4)} bytes")

    # =========================================================
    # PART 4: Patch 4.0 War Asset Bundles
    # =========================================================
    print("[4/4] Patching 4.0 War unit/city bundles & all 4 Scene UI bundles...")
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
        p = resolve_src_bundle(fn, args.backup, game_osx)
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

    # =========================================================
    # PART 5: Patch all 4 Scenes (locaId + linked TMP_Text + static TMP_Text)
    # =========================================================
    scenes4 = [
        ("6aee6a9eec03342dfb050ed711e9b51d.bundle", "MainMenu"),
        ("4182ee87c6a5799edf19c65b8e9703b3.bundle", "Sordland"),
        ("307d8cd378e8efa2bf43adab95b1b26d.bundle", "Rizia"),
        ("1dcfc8bb8912ef9c5b8a12bf9fdaba93.bundle", "Stories_NeutralLens"),
    ]

    for s4_fn, sname in scenes4:
        e4 = UnityPy.load(open(resolve_src_bundle(s4_fn, args.backup, game_osx), "rb").read())
        loca_cnt = 0
        linked_tmp_cnt = 0
        static_tmp_cnt = 0
        linked_tmp_pids = {}

        for o in e4.objects:
            if o.type.name != "MonoBehaviour":
                continue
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

        if loca_cnt > 0 or static_tmp_cnt > 0:
            out_s = os.path.join(out_osx, s4_fn)
            with open(out_s, "wb") as f:
                f.write(e4.file.save(packer="lz4"))
            report["scene_bundles_updated"][sname] = {
                "locaId_updated": loca_cnt,
                "linked_TMP_updated": linked_tmp_cnt,
                "static_TMP_updated": static_tmp_cnt,
            }
            report["modified_bundles"].append(s4_fn)

    nonzero_crc = check_catalog_crc(args.game_aa, report["modified_bundles"])
    report["nonzero_crc"] = nonzero_crc

    with open(os.path.join(args.out, "build_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n=== BUILD COMPLETE ===")
    print(f"Modified bundles: {len(report['modified_bundles'])}")
    print(f"Dialogue fragments matched: {report['dialogue_fragments_matched']}, Text: {report['dialogue_text_translated']}, MenuText: {report['dialogue_menutext_translated']}")
    print(f"Characters translated: {report['characters_translated']}, StoryPacks: {report['story_packs_translated']}")
    print(f"Entity tables updated: {len(report['entity_tables_updated'])} tables, total fields: {sum(v['fields_updated'] for v in report['entity_tables_updated'].values())}")
    print(f"War bundles updated: {report['war_bundles_updated']}")
    print(f"Scene UI updated: {report['scene_bundles_updated']}")
    print(f"Non-zero CRC in catalog.bin: {nonzero_crc}")


if __name__ == "__main__":
    main()
