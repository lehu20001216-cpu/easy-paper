"""Comprehensive unit and end-to-end tests for easy-paper v5."""
from __future__ import annotations

import copy
import io
import json
import re
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from easy_paper.cli import main as cli_main
from easy_paper.compiler import compile_from_text, compile_ir_to_pdf
from easy_paper.cropper import clamp_and_pad_bbox, crop_figure, load_pymupdf, render_key_pages
from easy_paper.ir_extract import IRExtractionError, extract_ir_json
from easy_paper.ir_schema import (
    EPISTEMIC_TAGS,
    IRValidationError,
    PAPER_TYPES,
    REVIEW_ATTRIBUTIONS,
    SCHEMA_VERSION,
    WRITING_MOVE_TYPES,
    validate_ir,
)
from easy_paper.prepare import prepare_paper
from save_guide import save_guide


def _make_sample_academic_pdf(dest: Path, *, review: bool = False) -> Path:
    """Create a realistic multi-page PDF with text, captions, and vector figures."""
    pymupdf = load_pymupdf()
    doc = pymupdf.open()

    # Page 1: Title + Abstract + Intro
    p1 = doc.new_page(width=595, height=842)
    title = (
        "Microstate Dynamics Across Neurodevelopmental Conditions: A Critical Review"
        if review
        else "Age-Related Modulation of Cognitive Control ERP Components in Go/NoGo Tasks"
    )
    p1.insert_text((50, 70), title, fontsize=14)
    p1.insert_text((50, 100), "Jane Doe, Wei Zhang (2026) · Journal of Cognitive Neuroscience", fontsize=10)
    p1.insert_text((50, 140), "1. Introduction", fontsize=12)
    p1.insert_text(
        (50, 165),
        "Cognitive control develops markedly across childhood and declines in aging.\n"
        "All participants gave written informed consent prior to EEG recording."
        if not review
        else "This review synthesizes 15 years of EEG microstate studies across clinical cohorts.",
        fontsize=10,
    )

    # Page 2: Vector chart (Fig. 1) + caption
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((50, 60), "2. Results" if not review else "2. Taxonomy of Theoretical Schools", fontsize=12)
    # Draw a crisp vector chart box inside normalized bbox ~ [0.10, 0.12, 0.90, 0.45]
    chart_rect = pymupdf.Rect(60, 110, 535, 360)
    p2.draw_rect(chart_rect, color=(0.1, 0.2, 0.4), fill=(0.95, 0.97, 1.0), width=1.5)
    # Axes
    p2.draw_line((110, 320), (500, 320), color=(0, 0, 0), width=1.2)
    p2.draw_line((110, 140), (110, 320), color=(0, 0, 0), width=1.2)
    # Bars / boxes
    bar_colors = [(0.15, 0.45, 0.75), (0.85, 0.45, 0.15), (0.15, 0.65, 0.55)]
    bar_heights = [110, 155, 85]
    bar_labels = ["Young", "Middle", "Older"] if not review else ["School A", "School B", "School C"]
    for idx, (h, col, lbl) in enumerate(zip(bar_heights, bar_colors, bar_labels)):
        x0 = 155 + idx * 115
        r = pymupdf.Rect(x0, 320 - h, x0 + 60, 320)
        p2.draw_rect(r, color=col, fill=col)
        p2.insert_text((x0 + 6, 338), lbl, fontsize=10)
    p2.insert_text((130, 130), "Fig. 1. Mean P300 Amplitude (uV) Across Groups" if not review else "Fig. 1. Three Competing Microstate Frameworks", fontsize=11)
    p2.insert_text(
        (50, 390),
        "Fig. 1. Grand-average N2/P300 amplitude modulation across age groups (p < 0.001)."
        if not review
        else "Fig. 1. Conceptual organization of three competing microstate schools.",
        fontsize=10,
    )

    # Page 3: References
    p3 = doc.new_page(width=595, height=842)
    p3.insert_text((50, 60), "References", fontsize=12)
    y = 90
    for i in range(1, 12):
        p3.insert_text(
            (50, y),
            f"{i}. Smith, J. A., & Lee, K. (20{10 + i % 10}). Neural markers of control. NeuroImage {i}: 100-120.",
            fontsize=9,
        )
        y += 20

    doc.save(str(dest))
    doc.close()
    return dest


def _sample_empirical_ir(n_pages: int = 3) -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "paper": {
            "title": "Age-Related Modulation of Cognitive Control ERP Components (#tag $x$ @ref *bold* _it_ <ok> \\slash [br])",
            "authors": ["Jane Doe", "Wei Zhang"],
            "year": 2026,
            "venue": "Journal of Cognitive Neuroscience",
            "doi": "10.1162/jocn_a_09999",
            "n_pages": n_pages,
            "paper_type": "empirical",
        },
        "extraction_warnings": [
            "Table 2 原始提取存在上标脱落（10⁻³ 曾显示为 10 3），已依据原 PDF 核对修正。"
        ],
        "page1_card": {
            "one_line_takeaway": "在视觉 Go/NoGo 任务中，老年组 NoGo-P300 潜伏期显著延长且额叶波幅偏移，但横断面设计仅支持年龄相关性而非因果退化机制。",
            "epistemic_tags": ["[相关性]", "[原研究结果]"],
            "background": "既有研究常把抑制控制（inhibitory control）衰退归因于前额叶整体萎缩，但很少在同一 Go/NoGo 范式下分离早期的冲突监测（N2）与晚期的反应抑制（P300）。",
            "research_question": "横跨青年、中年与老年群体时，N2 与 P300 两个 ERP 成分的波幅和潜伏期是否呈现不同的年龄轨迹？",
            "methods_or_organization": "横断面采集 N = 120 名健康被试（每组 40 人）在 64 导联 EEG 下的视觉 Go/NoGo 任务，伪迹剔除阈值 ±100 μV，采用混合效应模型检验组别×条件交互。",
            "core_results": "老年组 NoGo-P300 波幅在前额叶增强而顶叶减弱（η² = 0.24, p < 10⁻³），潜伏期每十年延长 12.4 ± 3.1 ms；但 N2 条件效应无显著组间差异（p ≥ .05）。",
            "conclusion_and_boundaries": "结果支持“前移代偿”模式与年龄相关，但因缺乏纵向追踪且未控制教育年限与反应时基线，不能直接推断神经代偿因果机制。",
            "key_numbers": [
                "N = 120 (3 × 40)",
                "η² = 0.24, p < 10⁻³",
                "阈值 ±100 μV",
                "α ≤ 0.01, r ≥ 0.45",
            ],
            "triage_verdict": "若你关注 ERP 成分分离（N2 vs. P300）或老龄化代偿假说，建议精读第 2–3 页并核对 Fig. 1；若需因果证据，本篇不适用。",
        },
        "deep_dive": [
            {
                "heading": "一、研究设计与预处理参数（Methods & Preprocessing）",
                "pages": [1, 2],
                "summary": "作者用视觉 Go/NoGo 范式区分冲突监测与反应抑制，并在关键参数中明确了 100 μV 伪迹阈值与混合效应模型。",
                "blocks": [
                    {
                        "title": "被试分组与 EEG 采集",
                        "epistemic_tag": "[原研究结果]",
                        "page": 1,
                        "content": "共招募 120 名健康成人（青年 20–30 岁、中年 40–55 岁、老年 65–78 岁，2 × 3 因子设计），采用 64 导联 EEG（采样率 500 Hz，滤波 0.1–30 Hz，伪迹剔除阈值 ±100 μV）。特殊符号测试：#hash $dollar$ @at *star* _under_ <lt> \\backslash。",
                    },
                    {
                        "title": "核心统计对比表",
                        "epistemic_tag": "[相关性]",
                        "page": 2,
                        "content": "表内汇总了三组在 NoGo-P300 与 N2 成分上的决定性对比。注意横断面组间差异只能表述为年龄相关模式，不可因果化。",
                        "table": {
                            "headers": ["成分 Component", "核心指标", "统计量", "边界备注"],
                            "rows": [
                                ["NoGo-P300", "前额叶波幅", "η² = 0.24, p < 10⁻³", "横断面相关，未控教育年限"],
                                ["NoGo-N2", "组别×条件交互", "F(2,117) = 1.42, p = .25", "未检出偏离可加性，不等于排除差异"],
                            ],
                        },
                    },
                ],
            },
            {
                "heading": "二、边界条件与未解问题（Boundaries & Limitations）",
                "pages": [2],
                "summary": "作者将前额叶 P300 增强解释为“神经代偿”，但该推断缺少行为表现正向关联的直接支持。",
                "blocks": [
                    {
                        "title": "代偿假说的推断跳跃",
                        "epistemic_tag": "[作者推断]",
                        "page": 2,
                        "content": "老年组前额叶 P300 增强并未伴随更高的 Go/NoGo 正确率（r = 0.08, p > .05），因此“代偿”属于作者基于既有文献的理论推断，而非本实验直接证实的因果机制。",
                    }
                ],
            },
        ],
        "figures": [
            {
                "id": "Fig. 1",
                "title": "三组被试 NoGo-P300 平均波幅对比",
                "page": 2,
                "inspected": True,
                "bbox": [0.09, 0.12, 0.91, 0.425],
                "what_to_look_at": "先看纵轴单位（μV）与三组柱状图高度差，重点比较 Middle 与 Older 组在额叶导联上的幅值反转。",
            },
            {
                "id": "Table 2",
                "title": "补充回归模型系数（未提供页面截图）",
                "page": 2,
                "inspected": False,
                "bbox": None,
                "what_to_look_at": "依据正文转述（未视觉核验）：核对原文 PDF 第 2 页中控制反应时后的标准化系数与 p < .05 阈值。",
            },
        ],
        "writing_exercises": [
            {
                "move_type": "Results",
                "move_name": "克制报告非显著交互作用（Bounded Null Reporting）",
                "page": 2,
                "source_sentence": "We observed no statistically significant Group x Condition interaction for N2 amplitude (p = .25).",
                "problem_solved": "帮助读者区分“未检测到显著差异”与“证明两组完全相同”，避免统计功效不足时下绝对结论。",
                "transfer_rule": "当交互项 p ≥ .05 且未进行等效性检验（TOST）时，使用 'observed no statistically significant ...' 而非 'ruled out'。",
                "caution": "切勿改写成 'Age had no effect on N2 conflict monitoring'，这会错误地把零假设未拒绝当作无效应证明。",
                "practice_prompt": "假设你的实验比较高/低负荷条件下的两组反应时，交互项 F(1, 58) = 0.94, p = .34。请用 1 句克制的学术英文报告该结果。",
            }
        ],
        "socratic_hooks": {
            "deep_dive_questions": [
                "如果前额叶 P300 增强真的代表代偿机制，它应该和行为正确率呈现怎样的相关方向？",
                "横断面研究与纵向追踪在区分“年龄效应”与“队列效应”上的核心差别是什么？",
            ],
            "grading_rubric": [
                "确认英文练习句未使用 causal verb（如 causes / drives / proves）描述横断面相关结果。",
                "确认非显著结果保留了统计量或检验条件，未声称证明了零效应。",
            ],
        },
    }


def _sample_review_ir(n_pages: int = 3) -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "paper": {
            "title": "Microstate Dynamics Across Neurodevelopmental Conditions: A Critical Review",
            "authors": ["Jane Doe", "Wei Zhang"],
            "year": 2026,
            "venue": "Neuroscience & Biobehavioral Reviews",
            "doi": None,
            "n_pages": n_pages,
            "paper_type": "review",
        },
        "extraction_warnings": [],
        "page1_card": {
            "one_line_takeaway": "本综述按“时间参数—空间拓扑—临床特异性”三轴梳理 15 年脑电微状态研究，指出跨诊断重叠高、尚缺乏单一疾病的特异性生物标志物。",
            "epistemic_tags": ["[综述作者观点·未核原文]", "[领域共识]"],
            "background": "脑电微状态（EEG microstates）被广泛用于精神与神经发育障碍研究，但各实验室聚类数与滤波参数不一，导致文献结论彼此冲突。",
            "research_question": "过去 15 年的微状态异常报道中，哪些属于跨研究可重复模式，哪些只是方法学异质性或单研究偶然发现？",
            "methods_or_organization": "本篇为叙事性综述（无实证 Methods 或元分析池化），作者按三大学派框架组织文献：经典四类微状态学派、高维聚类学派与动态转移概率学派。",
            "core_results": "跨研究最稳定的发现是微状态 C 持续时间与覆盖率升高，但该模式同时出现在多种临床群体中，对单一诊断缺乏区分度。",
            "conclusion_and_boundaries": "综述作者主张统一预处理管线并转向跨诊断维度模型；该主张属于综述作者立场，具体原始研究细节尚未逐篇核验原文。",
            "key_numbers": ["时间跨度 15 年", "3 大理论学派", "核心指标：微状态 C 覆盖率"],
            "triage_verdict": "适合快速建立脑电微状态领域的学派地图；若需引用具体效应量，必须回溯对应原始实证论文。",
        },
        "deep_dive": [
            {
                "heading": "一、综述组织框架：三大学派的分歧（Taxonomy of Schools）",
                "pages": [1, 2],
                "summary": "本文未进行新的数据采集或定量元分析，而是围绕三大方法学派的假设冲突展开对比。",
                "blocks": [
                    {
                        "title": "经典四类模板 vs. 数据驱动聚类",
                        "epistemic_tag": "[综述作者观点·未核原文]",
                        "review_attribution": "b",
                        "page": 2,
                        "content": "综述作者认为固定四类微状态（A/B/C/D）虽便于跨研究比较，但可能掩盖临床亚组的细微拓扑差异。注意此评价属于综述作者立场，并非所有原研究作者的共识。",
                    },
                    {
                        "title": "跨诊断非特异性",
                        "epistemic_tag": "[领域共识]",
                        "review_attribution": "c",
                        "page": 2,
                        "content": "多项独立研究均报告微状态 C 异常同时见于多种精神与神经发育障碍，学界普遍认可单一微状态指标尚不足以作为临床诊断工具。",
                    },
                    {
                        "title": "代表性原研究发现",
                        "epistemic_tag": "[原研究结果]",
                        "review_attribution": "a",
                        "page": 2,
                        "content": "据综述转述，多篇原研究在静息态闭眼范式下观察到微状态 D 持续时间缩短（p < .05），但具体样本量与伪迹阈值需核对原论文。",
                    },
                ],
            }
        ],
        "figures": [
            {
                "id": "Fig. 1",
                "title": "三大脑电微状态学派框架对比图",
                "page": 2,
                "inspected": True,
                "bbox": [0.09, 0.12, 0.91, 0.425],
                "what_to_look_at": "对比 School A / B / C 三条纵柱对应的核心假设维度，辨别综述作者如何划分不同研究传统。",
            }
        ],
        "writing_exercises": [
            {
                "move_type": "Synthesis",
                "move_name": "区分跨研究收敛与方法学异质性（Separating Convergence from Heterogeneity）",
                "page": 1,
                "source_sentence": "This review synthesizes 15 years of EEG microstate studies across clinical cohorts.",
                "problem_solved": "在综述开头清晰界定整合范围与对象，不暗示进行了定量元分析或原始数据采集。",
                "transfer_rule": "撰写叙事综述（narrative review）时，用 synthesizes / organizes 而非 meta-analyzes 或 establishes causal links。",
                "caution": None,
                "practice_prompt": "请用 1 句英文为你熟悉领域的叙事综述写一句开篇定位句，明确时间范围与研究对象，并避免夸大为因果定论。",
            }
        ],
        "socratic_hooks": {
            "deep_dive_questions": [
                "在综述中，如何区分“(b) 综述作者观点”与“(c) 领域共识”？如果混淆二者会对你的文献综述写作造成什么风险？"
            ],
            "grading_rubric": [
                "检查英文定位句是否准确匹配综述类型，未错误暗示开展了定量元分析或因果验证。"
            ],
        },
    }


class TestIRExtraction(unittest.TestCase):
    def test_pure_json_and_bom(self):
        payload = _sample_empirical_ir()
        raw = "\ufeff  \n" + json.dumps(payload, ensure_ascii=False) + "\n"
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["schema"], SCHEMA_VERSION)

    def test_fenced_json_with_surrounding_prose(self):
        payload = _sample_empirical_ir()
        raw = (
            "好的，我已经仔细阅读了论文和页面截图，下面是生成的 guide-ir/v5：\n\n"
            "```json\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
            + "\n```\n\n希望这份指南对你有帮助！如需修改请告诉我。"
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["paper"]["paper_type"], "empirical")

    def test_multiple_blocks_prefers_guide_ir(self):
        payload = _sample_review_ir()
        raw = (
            "先展示一个小配置：\n```json\n{\"note\": \"example\"}\n```\n"
            "以下是完整的精读指南 IR：\n```\n"
            + json.dumps(payload, ensure_ascii=False)
            + "\n```\n"
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["paper"]["paper_type"], "review")

    def test_unfenced_json_with_braces_in_prose(self):
        payload = _sample_empirical_ir()
        raw = (
            "Note {not valid json} before output:\n"
            + json.dumps(payload, ensure_ascii=False)
            + "\nTrailing remark {also not json}."
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["schema"], SCHEMA_VERSION)

    def test_invalid_text_raises(self):
        with self.assertRaises(IRExtractionError):
            extract_ir_json("Here is my summary without any JSON at all.")
        with self.assertRaises(IRExtractionError):
            extract_ir_json("   ")


class TestIRSchemaValidation(unittest.TestCase):
    def test_valid_empirical_and_review(self):
        emp = validate_ir(_sample_empirical_ir(n_pages=3), n_pages=3)
        self.assertEqual(emp["paper"]["paper_type"], "empirical")
        rev = validate_ir(_sample_review_ir(n_pages=3), n_pages=3)
        self.assertEqual(rev["paper"]["paper_type"], "review")

    def test_bare_epistemic_tag_normalized(self):
        ir = _sample_empirical_ir()
        ir["page1_card"]["epistemic_tags"] = ["相关性", "[原研究结果]"]
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(norm["page1_card"]["epistemic_tags"], ["[相关性]", "[原研究结果]"])

    def test_invalid_enums_and_missing_fields(self):
        ir = _sample_empirical_ir()
        ir["schema"] = "guide-ir/v4"
        ir["paper"]["paper_type"] = "blog_post"
        ir["page1_card"]["epistemic_tags"] = ["[瞎编标签]"]
        ir["deep_dive"][0]["blocks"][0]["review_attribution"] = "z"
        ir["writing_exercises"][0]["move_type"] = "Conclusion"
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        self.assertIn("schema", msg)
        self.assertIn("paper.paper_type", msg)
        self.assertIn("epistemic_tags", msg)
        self.assertIn("review_attribution", msg)
        self.assertIn("move_type", msg)

    def test_page_bounds_and_non_int_page(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["figures"][0]["page"] = 5  # > n_pages
        ir["writing_exercises"][0]["page"] = "1-2"  # trap 14 regression
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        self.assertIn("exceeds document page count", msg)
        self.assertIn("must be an integer", msg)

    def test_invalid_bboxes(self):
        for bad_bbox in (
            [0.5, 0.2, 0.4, 0.8],   # x0 >= x1
            [0.1, 0.8, 0.9, 0.2],   # y0 >= y1
            [-0.1, 0.1, 0.5, 0.5],  # < 0
            [0.1, 0.1, 1.2, 0.5],   # > 1
            [0.1, 0.1, 0.102, 0.5], # degenerate width
            [0.1, 0.2, 0.3],        # wrong length
        ):
            ir = copy.deepcopy(_sample_empirical_ir())
            ir["figures"][0]["bbox"] = bad_bbox
            with self.assertRaises(IRValidationError, msg=f"Should reject {bad_bbox}"):
                validate_ir(ir, n_pages=3)

    def test_null_optional_lists_normalized(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["extraction_warnings"] = None
        ir["page1_card"]["epistemic_tags"] = None
        ir["page1_card"]["key_numbers"] = None
        ir["deep_dive"][1]["blocks"] = None
        ir["deep_dive"][1]["pages"] = None
        ir["figures"] = None
        ir["socratic_hooks"] = {
            "deep_dive_questions": None,
            "grading_rubric": None,
        }
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(norm["extraction_warnings"], [])
        self.assertEqual(norm["page1_card"]["epistemic_tags"], [])
        self.assertEqual(norm["page1_card"]["key_numbers"], [])
        self.assertEqual(norm["deep_dive"][1]["blocks"], [])
        self.assertEqual(norm["deep_dive"][1]["pages"], [])
        self.assertEqual(norm["figures"], [])
        self.assertEqual(norm["socratic_hooks"]["deep_dive_questions"], [])
        self.assertEqual(norm["socratic_hooks"]["grading_rubric"], [])

    def test_table_validation_and_null_normalization(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["deep_dive"][0]["blocks"][1]["table"] = {
            "headers": ["Col A", "Col B"],
            "rows": [["x", None], [123, 4.5]],
        }
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(
            norm["deep_dive"][0]["blocks"][1]["table"]["rows"],
            [["x", "—"], [123, 4.5]],
        )

        # Null headers and null rows normalize cleanly
        ir_null = _sample_empirical_ir(n_pages=3)
        ir_null["deep_dive"][0]["blocks"][1]["table"] = {"headers": None, "rows": None}
        norm_null = validate_ir(ir_null, n_pages=3)
        self.assertEqual(norm_null["deep_dive"][0]["blocks"][1]["table"], {"headers": [], "rows": []})

        # Malformed tables must raise IRValidationError
        for bad_table in (
            "not-a-dict",
            ["a", "b"],
            {"headers": "not-a-list", "rows": []},
            {"headers": ["a"], "rows": "not-a-list"},
            {"headers": ["a"], "rows": ["not-a-row-list"]},
            {"headers": ["a"], "rows": [[{"nested": "bad"}]]},
        ):
            bad_ir = _sample_empirical_ir(n_pages=3)
            bad_ir["deep_dive"][0]["blocks"][1]["table"] = bad_table
            with self.assertRaises(IRValidationError, msg=f"Should reject table={bad_table!r}"):
                validate_ir(bad_ir, n_pages=3)

    def test_non_string_optional_fields_rejected(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["paper"]["venue"] = 2026
        ir["paper"]["doi"] = ["10.1234/abc"]
        ir["deep_dive"][0]["blocks"][0]["title"] = {"bad": True}
        ir["figures"][0]["title"] = 42
        ir["writing_exercises"][0]["move_name"] = False
        ir["writing_exercises"][0]["caution"] = 3.14
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        for field in (
            "paper.venue",
            "paper.doi",
            "deep_dive[0].blocks[0].title",
            "figures[0].title",
            "writing_exercises[0].move_name",
            "writing_exercises[0].caution",
        ):
            self.assertIn(field, msg)


class TestBinarySaveGuide(unittest.TestCase):
    def test_binary_pdf_versioning_preserves_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            draft = root / "draft.pdf"
            target = root / "guides" / "doe-2026.pdf"
            payloads = [
                b"%PDF-1.7\n\x00\xfe\xff version 1 binary payload",
                b"%PDF-1.7\n\x00\xfe\xff version 2 binary payload",
                b"%PDF-1.7\n\x00\xfe\xff version 3 binary payload",
            ]
            saved = []
            for blob in payloads:
                draft.write_bytes(blob)
                saved.append(save_guide(draft, target))
            self.assertEqual(
                [p.name for p in saved],
                ["doe-2026.pdf", "doe-2026-r2.pdf", "doe-2026-r3.pdf"],
            )
            self.assertEqual([p.read_bytes() for p in saved], payloads)


class TestCropper(unittest.TestCase):
    def test_clamp_and_pad_edges(self):
        px0, py0, px1, py1 = clamp_and_pad_bbox([0.005, 0.005, 0.995, 0.995], padding=0.02)
        self.assertEqual((px0, py0, px1, py1), (0.0, 0.0, 1.0, 1.0))

    def test_render_and_crop_real_pdf(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "paper.pdf")
            pngs = render_key_pages(pdf, [2], root / "pages", dpi=150)
            self.assertEqual(len(pngs), 1)
            self.assertTrue(pngs[0].is_file())

            cropped = crop_figure(pdf, page=2, bbox=[0.09, 0.12, 0.91, 0.44], out_path=root / "crop.png", dpi=200)
            self.assertTrue(cropped.is_file())
            with Image.open(cropped) as im:
                self.assertGreater(im.width, 400)
                self.assertGreater(im.height, 200)


class TestPrepareHandoff(unittest.TestCase):
    def test_prepare_generates_handoff_bundle(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "doe-2026.pdf")
            extracted = prepare_paper(pdf, out_root=root / "extracted", dpi=150)
            handoff = extracted / "handoff"
            for name in ("body.md", "meta.json", "figures.json", "PROMPT.md", "README_HANDOFF.txt"):
                self.assertTrue((handoff / name).is_file(), f"Missing {name} in handoff/")
            pngs = list(handoff.glob("page-*.png"))
            self.assertGreaterEqual(len(pngs), 1)
            prompt_text = (handoff / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn("guide-ir/v5", prompt_text)
            self.assertIn("`n_pages`", prompt_text)

    def test_prepare_rerun_cleans_stale_page_pngs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "doe-2026.pdf")
            extracted = prepare_paper(
                pdf, out_root=root / "extracted", dpi=150, explicit_pages=[1, 2, 3]
            )
            handoff = extracted / "handoff"
            pages_dir = extracted / "pages"
            self.assertEqual(
                sorted(p.name for p in handoff.glob("page-*.png")),
                ["page-001.png", "page-002.png", "page-003.png"],
            )
            self.assertEqual(
                sorted(p.name for p in pages_dir.glob("page-*.png")),
                ["page-001.png", "page-002.png", "page-003.png"],
            )

            # Re-run with narrower page selection: stale page-001.png and page-003.png must be removed
            prepare_paper(pdf, out_root=root / "extracted", dpi=150, explicit_pages=[2])
            self.assertEqual(
                sorted(p.name for p in handoff.glob("page-*.png")),
                ["page-002.png"],
            )
            self.assertEqual(
                sorted(p.name for p in pages_dir.glob("page-*.png")),
                ["page-002.png"],
            )


class TestCompileEndToEnd(unittest.TestCase):
    def test_compile_empirical_and_review_to_pdf(self):
        pymupdf = load_pymupdf()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Empirical paper (wrapped in prose + ```json fence)
            emp_pdf = _make_sample_academic_pdf(root / "empirical.pdf", review=False)
            emp_raw = "以下是模型输出：\n```json\n" + json.dumps(_sample_empirical_ir(), ensure_ascii=False) + "\n```\n完成！"
            out_emp, warn_emp = compile_from_text(
                emp_raw,
                output_pdf=root / "guides" / "empirical-guide.pdf",
                pdf_path=emp_pdf,
            )
            self.assertEqual(warn_emp, [], f"Unexpected warnings: {warn_emp}")
            self.assertTrue(out_emp.is_file())

            with pymupdf.open(str(out_emp)) as doc:
                self.assertGreaterEqual(len(doc), 2)
                p1_text = doc[0].get_text()
                p2_text = doc[1].get_text()
                full_text = "\n".join(page.get_text() for page in doc)
                # Page 1 strict fit: triage verdict on page 1, deep-dive section starts on page 2
                self.assertIn("精读决策建议", p1_text)
                self.assertIn("一、研究设计与预处理参数", p2_text)
                # Special Typst characters preserved literally
                for token in ("#tag", "$x$", "@ref", "*bold*", "_it_", "<ok>", "\\slash", "[br]"):
                    self.assertIn(token, full_text)
                # CJK + math/statistical symbols preserved
                for sym in ("η² = 0.24", "10⁻³", "±100 μV", "α ≤ 0.01", "r ≥ 0.45", "3 × 40"):
                    self.assertIn(sym, full_text)
                # Fallback card rendered for uninspected Table 2
                self.assertIn("原图未嵌入", full_text)

            # 2. Review paper (3-tier attribution + no empirical Methods template)
            rev_pdf = _make_sample_academic_pdf(root / "review.pdf", review=True)
            out_rev, warn_rev = compile_ir_to_pdf(
                _sample_review_ir(),
                output_pdf=root / "guides" / "review-guide.pdf",
                pdf_path=rev_pdf,
            )
            self.assertEqual(warn_rev, [], f"Unexpected warnings: {warn_rev}")
            with pymupdf.open(str(out_rev)) as doc:
                self.assertGreaterEqual(len(doc), 2)
                p1_text = doc[0].get_text()
                full_text = "\n".join(page.get_text() for page in doc)
                self.assertIn("综述组织框架与学派脉络", p1_text)
                self.assertIn("(a) 原研究结果", full_text)
                self.assertIn("(b) 综述作者观点·未核原文", full_text)
                self.assertIn("(c) 领域共识", full_text)

    def test_cli_validate_and_compile(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir_file = root / "guide-ir.json"
            ir_file.write_text(json.dumps(_sample_review_ir(), ensure_ascii=False), encoding="utf-8")
            rc = cli_main(["validate", str(ir_file), "--n-pages", "3"])
            self.assertEqual(rc, 0)

            bad_file = root / "bad.json"
            bad_file.write_text('{"schema": "wrong"}', encoding="utf-8")
            rc_bad = cli_main(["validate", str(bad_file)])
            self.assertEqual(rc_bad, 2)

    def test_compile_with_null_socratic_hooks_and_null_table_cells(self):
        pymupdf = load_pymupdf()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir = _sample_empirical_ir(n_pages=3)
            ir["socratic_hooks"] = {
                "deep_dive_questions": None,
                "grading_rubric": None,
            }
            ir["deep_dive"][0]["blocks"][1]["table"] = {
                "headers": ["Metric", "Value"],
                "rows": [["x", None], ["y", 42]],
            }
            # Also add a block with null headers/rows to verify it skips cleanly
            ir["deep_dive"][0]["blocks"].append(
                {
                    "title": "空表边界测试",
                    "content": "验证 headers 和 rows 为 null 时不会导致 Typst 崩溃。",
                    "table": {"headers": None, "rows": None},
                }
            )
            out_pdf, warnings = compile_ir_to_pdf(
                ir,
                output_pdf=root / "guides" / "null-edge.pdf",
                pdf_path=None,
            )
            self.assertEqual(warnings, [], f"Unexpected Typst warnings: {warnings}")
            self.assertTrue(out_pdf.is_file())
            with pymupdf.open(str(out_pdf)) as doc:
                full_text = "\n".join(page.get_text() for page in doc)
                self.assertIn("Metric", full_text)
                self.assertIn("—", full_text)
                self.assertIn("42", full_text)

    def test_cli_missing_file_returns_nonzero_without_traceback(self):
        with TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "does-not-exist.json")
            missing_pdf = str(Path(tmp) / "does-not-exist.pdf")

            for argv in (
                ["validate", missing],
                ["compile", missing],
                ["prepare", missing_pdf, "--out", tmp],
            ):
                stderr_buf = io.StringIO()
                with redirect_stderr(stderr_buf):
                    rc = cli_main(argv)
                self.assertNotEqual(rc, 0, f"Expected non-zero exit code for {argv}")
                err_out = stderr_buf.getvalue()
                self.assertIn("ERROR:", err_out)
                self.assertNotIn("Traceback", err_out)


class TestWebSkillAndPromptSync(unittest.TestCase):
    REPO_ROOT = Path(__file__).resolve().parent
    WEB_SKILL_DIR = REPO_ROOT / "web-skill"
    WEB_SKILL_PATH = WEB_SKILL_DIR / "SKILL.md"
    WEB_PROMPT_PATH = REPO_ROOT / "prompts" / "layer2_web_prompt.md"

    def test_web_skill_exists_with_valid_frontmatter_and_zero_scripts(self):
        self.assertTrue(self.WEB_SKILL_PATH.is_file(), "web-skill/SKILL.md must exist")
        self.assertFalse(
            (self.WEB_SKILL_DIR / "scripts").exists(),
            "web-skill/ must not contain a scripts/ directory",
        )

        text = self.WEB_SKILL_PATH.read_text(encoding="utf-8")
        fm_match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
        self.assertIsNotNone(fm_match, "web-skill/SKILL.md must start with YAML frontmatter")
        frontmatter = fm_match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name:\s*easy-paper\s*$")
        desc_match = re.search(r"(?m)^description:\s*(.+)$", frontmatter)
        self.assertIsNotNone(desc_match, "Frontmatter must include a non-empty description")
        self.assertGreater(len(desc_match.group(1).strip()), 20)

        # Must contain zero CLI/script execution directives or broken local-file references
        forbidden_patterns = (
            r"easy-paper\s+prepare",
            r"\bpython3?\b",
            r"\bpip\s+install\b",
            r"```(?:bash|sh|shell)\b",
            r"\.\./prompts/",
            r"prompts/layer2_web_prompt\.md",
            r"easy_paper/",
            r"pdf2md\.py",
            r"save_guide\.py",
        )
        for pat in forbidden_patterns:
            self.assertIsNone(
                re.search(pat, text, flags=re.IGNORECASE),
                f"web-skill/SKILL.md must not contain forbidden pattern: {pat}",
            )

        # Must cover both handoff/ bundle and direct PDF upload, plus embedded socratic-tutor workflow
        for required_token in (
            SCHEMA_VERSION,
            "handoff/",
            "body.md",
            "meta.json",
            "figures.json",
            "page-*.png",
            "PDF",
            "socratic-tutor",
            "deep_dive_questions",
            "grading_rubric",
        ):
            self.assertIn(required_token, text, f"web-skill/SKILL.md missing {required_token!r}")

    def test_web_skill_and_layer2_prompt_stay_schema_consistent(self):
        required_top_keys = (
            "schema",
            "paper",
            "extraction_warnings",
            "page1_card",
            "deep_dive",
            "figures",
            "writing_exercises",
            "socratic_hooks",
        )
        for path in (self.WEB_SKILL_PATH, self.WEB_PROMPT_PATH):
            text = path.read_text(encoding="utf-8")
            self.assertIn(SCHEMA_VERSION, text, f"{path.name} missing {SCHEMA_VERSION}")
            self.assertIn("socratic-tutor", text, f"{path.name} missing socratic-tutor section")
            for key in required_top_keys:
                self.assertIn(f'"{key}"', text, f"{path.name} missing top-level key {key!r}")
            for ptype in PAPER_TYPES:
                self.assertIn(ptype, text, f"{path.name} missing paper_type {ptype!r}")
            for tag in EPISTEMIC_TAGS:
                self.assertIn(tag, text, f"{path.name} missing epistemic tag {tag!r}")
            for move in WRITING_MOVE_TYPES:
                self.assertIn(move, text, f"{path.name} missing writing move {move!r}")
            for label in REVIEW_ATTRIBUTIONS.values():
                self.assertIn(label, text, f"{path.name} missing review attribution {label!r}")

            # Embedded JSON template must itself parse and pass strict validate_ir()
            parsed = extract_ir_json(text)
            validated = validate_ir(parsed)
            self.assertEqual(validated["schema"], SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
