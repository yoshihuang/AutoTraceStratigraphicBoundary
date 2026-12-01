# -*- coding: utf-8 -*-
"""UI strings of the boundary point check (merged into i18n.STRINGS)."""

# fmt: off
STRINGS = {
    "act_check": {
        "en": "Check stratigraphic boundary points…", "zh_TW": "檢核地層界線點…",
        "zh_CN": "检核地层界线点…", "ja": "地層境界点の検査…"},
    "act_apply": {
        "en": "Apply accepted check suggestions…", "zh_TW": "套用檢核建議…",
        "zh_CN": "套用检核建议…", "ja": "検査の提案を適用…"},
    "alg_check": {
        "en": "Check stratigraphic boundary points", "zh_TW": "檢核地層界線點",
        "zh_CN": "检核地层界线点", "ja": "地層境界点の検査"},
    "alg_apply": {
        "en": "Apply accepted check suggestions", "zh_TW": "套用檢核建議",
        "zh_CN": "套用检核建议", "ja": "検査の提案を適用"},
    "help_check": {
        "en": "<p>Checks the boundary points before tracing and lists the doubtful ones with a suggested correction. "
              "Nothing is changed: review the issue layer, set <b>apply</b> = 1 (use the suggestion) or 2 (delete the "
              "point) and run <i>Apply accepted check suggestions</i>, which writes a corrected copy of the points.</p>"
              "<p>Checks: unit codes (missing, not in the stratigraphic table, upper = lower, order reversed), contact "
              "types against the series and kinds of the table, missing attitudes, attitudes against the neighbouring "
              "points of the same contact, the bedding plane against the younger and older contacts nearby (reversed "
              "dip direction), three-point height misfits, unconformity points off their surface, duplicate points and "
              "table units no point uses. Points are compared only within one fault block, attitudes only on one fold "
              "limb.</p><p>The stratigraphic table (optional) is a geology map or any layer with unit code and "
              "<code>strat_order</code> (and <code>series</code>, <code>kind</code>); without it the order is taken "
              "from the points themselves.</p>",
        "zh_TW": "<p>在繪製預判線之前檢查地層界線點，列出可疑的點與建議修正。本工具不修改任何資料：請檢視檢核圖層，"
                 "把 <b>apply</b> 設為 1（採用建議）或 2（刪除此點），再執行「套用檢核建議」，產生修正後的點位複本。</p>"
                 "<p>檢查項目：地層代號（缺漏、不在地層表中、上下相同、上下顛倒）、接觸類型與地層表的層序及岩類是否一致、"
                 "位態缺漏、位態與同一界線鄰近點是否一致、層面與附近較新及較老界線的上下關係（傾向是否相反）、"
                 "三點問題的高程差、不整合點偏離其不整合面、重複點，以及地層表中沒有點使用的地層。"
                 "只比較同一斷層塊內的點，位態只比較同一褶皺翼的點。</p>"
                 "<p>地層表（選填）可用地質圖或任何含地層代號與 <code>strat_order</code>（以及 <code>series</code>、"
                 "<code>kind</code>）的圖層；未提供時，地層順序由點位本身推定。</p>",
        "zh_CN": "<p>在绘制预判线之前检查地层界线点，列出可疑的点与建议修正。本工具不修改任何数据：请检视检核图层，"
                 "把 <b>apply</b> 设为 1（采用建议）或 2（删除此点），再执行“套用检核建议”，产生修正后的点位副本。</p>"
                 "<p>检查项目：地层代号（缺漏、不在地层表中、上下相同、上下颠倒）、接触类型与地层表的层序及岩类是否一致、"
                 "产状缺漏、产状与同一界线邻近点是否一致、层面与附近较新及较老界线的上下关系（倾向是否相反）、"
                 "三点问题的高程差、不整合点偏离其不整合面、重复点，以及地层表中没有点使用的地层。"
                 "只比较同一断层块内的点，产状只比较同一褶皱翼的点。</p>"
                 "<p>地层表（可选）可用地质图或任何含地层代号与 <code>strat_order</code>（以及 <code>series</code>、"
                 "<code>kind</code>）的图层；未提供时，地层顺序由点位本身推定。</p>",
        "ja": "<p>境界線を描く前に地層境界点を検査し、疑わしい点と修正の提案を一覧にします。データは変更しません。"
              "検査レイヤを確認して <b>apply</b> を 1（提案を採用）または 2（点を削除）にし、「検査の提案を適用」を実行すると、"
              "修正した点のコピーを作ります。</p>"
              "<p>検査項目：地層コード（欠落、層序表にない、上下同じ、上下逆）、接触タイプと層序表の層群・岩種の整合、"
              "姿勢の欠落、同じ境界の近傍点との姿勢の差、近くの新しい境界・古い境界と層理面の上下関係（傾斜方位の逆転）、"
              "三点問題の高さの差、不整合点の不整合面からのずれ、重複点、どの点も使わない層序表の地層。"
              "比較は同じ断層ブロック内、姿勢は同じ褶曲翼の点だけです。</p>"
              "<p>層序表（任意）は地質図、または地層コードと <code>strat_order</code>（と <code>series</code>、"
              "<code>kind</code>）を持つレイヤです。ない場合は点から層序を推定します。</p>"},
    "help_apply": {
        "en": "<p>Writes a copy of the boundary points with the suggestions of the check layer applied where "
              "<b>apply</b> = 1, without the points where <b>apply</b> = 2. Field <code>qc_fix</code> lists the checks "
              "applied to each point. The original layer is not changed.</p>",
        "zh_TW": "<p>產生地層界線點的複本：檢核圖層中 <b>apply</b> = 1 的建議會寫入，<b>apply</b> = 2 的點會刪除。"
                 "欄位 <code>qc_fix</code> 記錄每點套用了哪些檢核。原始圖層不會被修改。</p>",
        "zh_CN": "<p>产生地层界线点的副本：检核图层中 <b>apply</b> = 1 的建议会写入，<b>apply</b> = 2 的点会删除。"
                 "字段 <code>qc_fix</code> 记录每点套用了哪些检核。原始图层不会被修改。</p>",
        "ja": "<p>地層境界点のコピーを作ります。検査レイヤで <b>apply</b> = 1 の提案を書き込み、<b>apply</b> = 2 の点は除きます。"
              "フィールド <code>qc_fix</code> に適用した検査を記録します。元のレイヤは変更しません。</p>"},
    "q_strat": {
        "en": "Stratigraphic table (optional: geology map or a table with unit code and strat_order)",
        "zh_TW": "地層表（選填：地質圖，或含地層代號與 strat_order 的圖層）",
        "zh_CN": "地层表（可选：地质图，或含地层代号与 strat_order 的图层）",
        "ja": "層序表（任意：地質図、または地層コードと strat_order を持つレイヤ）"},
    "q_folds": {"en": "Fold axial traces (optional)", "zh_TW": "褶皺軸跡（選填）", "zh_CN": "褶皱轴迹（可选）",
                "ja": "褶曲軸跡（任意）"},
    "q_bedding": {
        "en": "Bedding attitudes (optional; measured dips to compare with)", "zh_TW": "層理位態（選填；用來比對的實測位態）",
        "zh_CN": "层理产状（可选；用来比对的实测产状）", "ja": "層理の姿勢（任意。比較する実測値）"},
    "q_msg_bedding": {"en": "Bedding attitudes: {n}.", "zh_TW": "層理位態：{n} 筆。", "zh_CN": "层理产状：{n} 笔。",
                      "ja": "層理の姿勢：{n} 件。"},
    "q_radius": {"en": "Neighbourhood radius (m, 0 = auto)", "zh_TW": "鄰近點搜尋半徑（m，0＝自動）",
                 "zh_CN": "邻近点搜索半径（m，0＝自动）", "ja": "近傍の半径（m、0＝自動）"},
    "q_dup": {"en": "Duplicate distance (m)", "zh_TW": "重複點距離（m）", "zh_CN": "重复点距离（m）", "ja": "重複とみなす距離（m）"},
    "q_misfit": {"en": "Height misfit tolerance (m)", "zh_TW": "高程差容許值（m）", "zh_CN": "高程差容许值（m）",
                 "ja": "高さの差の許容値（m）"},
    "q_output": {"en": "Point check (issues)", "zh_TW": "界線點檢核", "zh_CN": "界线点检核", "ja": "境界点の検査"},
    "q_issues": {"en": "Check layer (with field apply)", "zh_TW": "檢核圖層（含 apply 欄位）",
                 "zh_CN": "检核图层（含 apply 字段）", "ja": "検査レイヤ（apply フィールド付き）"},
    "q_fixed": {"en": "Boundary points (corrected)", "zh_TW": "地層界線點（修正後）", "zh_CN": "地层界线点（修正后）",
                "ja": "地層境界点（修正後）"},
    "q_sev_error": {"en": "error", "zh_TW": "錯誤", "zh_CN": "错误", "ja": "エラー"},
    "q_sev_warning": {"en": "warning", "zh_TW": "警告", "zh_CN": "警告", "ja": "警告"},
    "q_sev_info": {"en": "info", "zh_TW": "提示", "zh_CN": "提示", "ja": "情報"},
    "q_msg_table": {"en": "Stratigraphic table: {n} units.", "zh_TW": "地層表：{n} 個地層。",
                    "zh_CN": "地层表：{n} 个地层。", "ja": "層序表：{n} 地層。"},
    "q_msg_table_fields": {
        "en": "Stratigraphic table: unit code or strat_order field not found, not used.",
        "zh_TW": "地層表：找不到地層代號或 strat_order 欄位，未使用。",
        "zh_CN": "地层表：找不到地层代号或 strat_order 字段，未使用。",
        "ja": "層序表：地層コードまたは strat_order が見つからないため使いません。"},
    "q_msg_table_empty": {
        "en": "Stratigraphic table '{layer}' has no unit with strat_order (empty layer, e.g. a temporary layer of an "
              "earlier run that was emptied when the project was reopened?): checked without a table.",
        "zh_TW": "地層表「{layer}」沒有任何含 strat_order 的地層（圖層是空的？例如先前執行產生的暫存圖層，重新開啟專案後即為空）：改為不使用地層表檢核。",
        "zh_CN": "地层表“{layer}”没有任何含 strat_order 的地层（图层是空的？例如先前执行产生的临时图层，重新打开工程后即为空）：改为不使用地层表检核。",
        "ja": "層序表「{layer}」に strat_order のある地層がありません（空のレイヤ？前回の一時レイヤはプロジェクトを開き直すと空になります）：層序表なしで検査します。"},
    "q_msg_none": {
        "en": "No issue found at the {t} points.", "zh_TW": "{t} 點中未發現問題。", "zh_CN": "{t} 点中未发现问题。",
        "ja": "{t} 点に問題は見つかりませんでした。"},
    "q_msg_no_table": {
        "en": "No stratigraphic table: the order of the units is taken from the points (series and kinds are not "
              "checked).",
        "zh_TW": "未提供地層表：地層順序由點位推定（不檢查層序與岩類）。",
        "zh_CN": "未提供地层表：地层顺序由点位推定（不检查层序与岩类）。",
        "ja": "層序表なし：層序は点から推定します（層群と岩種は検査しません）。"},
    "q_msg_done": {
        "en": "{n} issues at {p} of {t} points ({c}). Set apply = 1 / 2 in the check layer, then run Apply accepted "
              "check suggestions.",
        "zh_TW": "{t} 點中有 {p} 點共 {n} 個問題（{c}）。請在檢核圖層把 apply 設為 1／2，再執行「套用檢核建議」。",
        "zh_CN": "{t} 点中有 {p} 点共 {n} 个问题（{c}）。请在检核图层把 apply 设为 1／2，再执行“套用检核建议”。",
        "ja": "{t} 点中 {p} 点で {n} 件（{c}）。検査レイヤで apply を 1／2 にし、「検査の提案を適用」を実行してください。"},
    "q_msg_applied": {
        "en": "{a} accepted suggestions: {n} points corrected, {d} points deleted.",
        "zh_TW": "採用 {a} 項建議：修正 {n} 點，刪除 {d} 點。",
        "zh_CN": "采用 {a} 项建议：修正 {n} 点，删除 {d} 点。",
        "ja": "採用した提案 {a} 件：{n} 点を修正、{d} 点を削除。"},
    "q_msg_not_issues": {
        "en": "The check layer needs the fields src_fid and apply (the output of Check stratigraphic boundary points).",
        "zh_TW": "檢核圖層需有 src_fid 與 apply 欄位（「檢核地層界線點」的輸出）。",
        "zh_CN": "检核图层需有 src_fid 与 apply 字段（“检核地层界线点”的输出）。",
        "ja": "検査レイヤには src_fid と apply が必要です（「地層境界点の検査」の出力）。"},
    "q_trace_warn": {
        "en": "{n} points look doubtful ({c}); run Check stratigraphic boundary points to see them and the suggested "
              "corrections.",
        "zh_TW": "有 {n} 點可能有誤（{c}），建議先執行「檢核地層界線點」查看問題與建議修正。",
        "zh_CN": "有 {n} 点可能有误（{c}），建议先执行“检核地层界线点”查看问题与建议修正。",
        "ja": "{n} 点に疑いがあります（{c}）。「地層境界点の検査」で問題と修正案を確認してください。"},
    # issue messages
    "q_A1": {"en": "Upper or lower unit missing.", "zh_TW": "缺少上部或下部地層。", "zh_CN": "缺少上部或下部地层。",
             "ja": "上位または下位の地層がありません。"},
    "q_A2": {"en": "Unit code {code} is not in the stratigraphic table. Closest: {cands}",
             "zh_TW": "地層代號 {code} 不在地層表中。相近代號：{cands}",
             "zh_CN": "地层代号 {code} 不在地层表中。相近代号：{cands}",
             "ja": "地層コード {code} は層序表にありません。近いコード：{cands}"},
    "q_A3": {"en": "Upper and lower unit are the same ({u}).", "zh_TW": "上下地層相同（{u}）。",
             "zh_CN": "上下地层相同（{u}）。", "ja": "上位と下位が同じ地層です（{u}）。"},
    "q_A4": {"en": "Upper {u} is older than lower {d}: swap them?", "zh_TW": "上部 {u} 比下部 {d} 老：上下顛倒？",
             "zh_CN": "上部 {u} 比下部 {d} 老：上下颠倒？", "ja": "上位 {u} が下位 {d} より古い：上下が逆？"},
    "q_A5": {"en": "Conformable contact {u}/{d} but {miss} missing between them (fault, pinch-out or wrong code?).",
             "zh_TW": "整合接觸 {u}/{d}，但中間缺少 {miss}（斷層、尖滅或代號有誤？）。",
             "zh_CN": "整合接触 {u}/{d}，但中间缺少 {miss}（断层、尖灭或代号有误？）。",
             "ja": "整合 {u}/{d} の間に {miss} がありません（断層・尖滅・コード誤り？）。"},
    "q_B1": {"en": "Contact C, but {u} (series {su}) and {d} (series {sd}) are separated by an unconformity: contact "
                   "U, or correct the series in the table.",
             "zh_TW": "接觸類型為 C，但 {u}（series {su}）與 {d}（series {sd}）之間有不整合：應為 U，或修正地層表的 series。",
             "zh_CN": "接触类型为 C，但 {u}（series {su}）与 {d}（series {sd}）之间有不整合：应为 U，或修正地层表的 series。",
             "ja": "接触 C ですが、{u}（series {su}）と {d}（series {sd}）の間は不整合です：U にするか、層序表の series を修正。"},
    "q_B2": {"en": "Contact U, but {u} and {d} are in the same series ({s}): contact C, or correct the series.",
             "zh_TW": "接觸類型為 U，但 {u} 與 {d} 同屬 series {s}：應為 C，或修正地層表的 series。",
             "zh_CN": "接触类型为 U，但 {u} 与 {d} 同属 series {s}：应为 C，或修正地层表的 series。",
             "ja": "接触 U ですが、{u} と {d} は同じ series {s} です：C にするか、series を修正。"},
    "q_B3": {"en": "{u} is a valley fill / terrace (kind fill) but the contact is {c}: contact I, or kind sed in the "
                   "table.",
             "zh_TW": "{u} 為河谷填積／階地（kind = fill），但接觸類型為 {c}：應為 I，或把地層表的 kind 改為 sed。",
             "zh_CN": "{u} 为河谷充填／阶地（kind = fill），但接触类型为 {c}：应为 I，或把地层表的 kind 改为 sed。",
             "ja": "{u} は谷埋め・段丘（kind = fill）ですが接触は {c} です：I にするか、層序表の kind を sed に。"},
    "q_B4": {"en": "Contact type '{c}' not understood (C / U / I).", "zh_TW": "無法辨識的接觸類型「{c}」（應為 C／U／I）。",
             "zh_CN": "无法辨识的接触类型“{c}”（应为 C／U／I）。", "ja": "接触タイプ「{c}」が不明です（C／U／I）。"},
    "q_C1": {"en": "Conformable contact without a valid attitude (dip {dip}, dip direction {dd}).",
             "zh_TW": "整合接觸點缺少有效位態（傾角 {dip}、傾向 {dd}）。",
             "zh_CN": "整合接触点缺少有效产状（倾角 {dip}、倾向 {dd}）。",
             "ja": "整合の点に有効な姿勢がありません（傾斜 {dip}、傾斜方位 {dd}）。"},
    "q_D1": {"en": "Attitude {att} differs from the {n} nearby points of the same contact (median {med}).",
             "zh_TW": "位態 {att} 與同一界線鄰近 {n} 點（中位數 {med}）不一致。",
             "zh_CN": "产状 {att} 与同一界线邻近 {n} 点（中位数 {med}）不一致。",
             "ja": "姿勢 {att} が同じ境界の近傍 {n} 点（中央値 {med}）と異なります。"},
    "q_D2": {"en": "{bad} of {n} nearby contacts are on the wrong side of the bedding plane (younger below / older "
                   "above): dip direction reversed?",
             "zh_TW": "附近 {n} 個界線點中有 {bad} 個位於層面錯誤的一側（較新者在下方或較老者在上方）：傾向是否相反？",
             "zh_CN": "附近 {n} 个界线点中有 {bad} 个位于层面错误的一侧（较新者在下方或较老者在上方）：倾向是否相反？",
             "ja": "近くの境界 {n} 点中 {bad} 点が層理面の逆側にあります（新しい層が下・古い層が上）：傾斜方位が逆？"},
    "q_D3": {"en": "The bedding planes of nearby points of the same contact predict a height {m} m off here "
                   "(about {dist} m away): check the position, attitude or units.",
             "zh_TW": "同一界線鄰近點的層面推算此處高程差 {m} m（距離約 {dist} m）：請檢查位置、位態或地層。",
             "zh_CN": "同一界线邻近点的层面推算此处高程差 {m} m（距离约 {dist} m）：请检查位置、产状或地层。",
             "ja": "同じ境界の近傍点の層理面から、ここの高さが {m} m ずれます（約 {dist} m 先）：位置・姿勢・地層を確認。"},
    "q_D4": {"en": "Attitude {att} differs from the {n} bedding attitudes measured nearby (median {med}).",
             "zh_TW": "位態 {att} 與附近 {n} 筆實測層理位態（中位數 {med}）不一致。",
             "zh_CN": "产状 {att} 与附近 {n} 笔实测层理产状（中位数 {med}）不一致。",
             "ja": "姿勢 {att} が近くの層理の実測 {n} 件（中央値 {med}）と異なります。"},
    "q_E1": {"en": "Unconformity point {m} m off the surface of its {n} neighbours of the same contact.",
             "zh_TW": "不整合點與同一界線鄰近 {n} 點構成的面相差 {m} m。",
             "zh_CN": "不整合点与同一界线邻近 {n} 点构成的面相差 {m} m。",
             "ja": "不整合点が同じ境界の近傍 {n} 点の面から {m} m ずれています。"},
    "q_F1": {"en": "Within the duplicate distance of point {other} (same data: {same}).",
             "zh_TW": "與點 {other} 距離過近（資料相同：{same}）。",
             "zh_CN": "与点 {other} 距离过近（数据相同：{same}）。",
             "ja": "点 {other} に近すぎます（同じデータ：{same}）。"},
    "q_G1": {"en": "Unit {code} of the stratigraphic table is used by no point (similar: {near}).",
             "zh_TW": "地層表中的 {code} 沒有任何點使用（相近代號：{near}）。",
             "zh_CN": "地层表中的 {code} 没有任何点使用（相近代号：{near}）。",
             "ja": "層序表の {code} はどの点も使っていません（近いコード：{near}）。"},
}
