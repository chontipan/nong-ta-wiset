import re
import shutil
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

DOCS_DIR = Path(r"c:\Users\Chontipan-PC\Documents\Waste\docs")
LATEX_DIR = DOCS_DIR / "engineering_access_latex"
LATEX_DIR.mkdir(parents=True, exist_ok=True)

FIG1_SRC = DOCS_DIR / "fig1_framework_en.jpg"
FIG_ARCH_SRC = DOCS_DIR / "fig_architecture_en.jpg"
FIG2_SRC = DOCS_DIR / "fig2_results_en.jpg"
FIG3_SRC = DOCS_DIR / "fig3_confusion_en.jpg"
OUT_DOCX = DOCS_DIR / "paper_nongtawiset_engineering_access.docx"
OUT_BLIND_DOCX = DOCS_DIR / "paper_nongtawiset_engineering_access_blind.docx"
OUT_TITLE_DOCX = DOCS_DIR / "paper_nongtawiset_engineering_access_title_page.docx"
OUT_TEX = LATEX_DIR / "main.tex"
OUT_BIB = LATEX_DIR / "references.bib"

DOCX_REF_MAP = {
    "tab:studies": "Table 1",
    "tab:se_arch": "Table 2",
    "tab:cross_domain": "Table 3",
    "tab:few_shot": "Table 4",
    "tab:quant": "Table 5",
    "fig:framework": "Fig. 1",
    "fig:architecture": "Fig. 2",
    "fig:results": "Fig. 3",
    "fig:confusion": "Fig. 4",
    "eq:cosine_group": "(1)",
    "sec:quant": "4.3",
}

FONT_NAME = "Times New Roman"

# Strictly ordered by first appearance in the manuscript (1..22)
REFS = [
    (
        "pcd2025",
        "Pollution Control Department, Thailand State of Pollution Report 2024. Bangkok, Thailand: Ministry of Natural Resources and Environment, 2025. [Online]. Available: https://www.pcd.go.th",
        """@techreport{pcd2025,
  author      = {{Pollution Control Department}},
  title       = {Thailand State of Pollution Report 2024},
  institution = {Ministry of Natural Resources and Environment},
  address     = {Bangkok, Thailand},
  year        = {2025},
  url         = {https://www.pcd.go.th}
}""",
    ),
    (
        "pcd2024",
        "Pollution Control Department, Report on Thailand Municipal Solid Waste Disposal Facilities 2023. Bangkok, Thailand: Ministry of Natural Resources and Environment, 2024. [Online]. Available: https://www.pcd.go.th",
        """@techreport{pcd2024,
  author      = {{Pollution Control Department}},
  title       = {Report on Thailand Municipal Solid Waste Disposal Facilities 2023},
  institution = {Ministry of Natural Resources and Environment},
  address     = {Bangkok, Thailand},
  year        = {2024},
  url         = {https://www.pcd.go.th}
}""",
    ),
    (
        "bangkokbiz2020",
        'Bangkok Biz News, "Mae Chan waste model: Sort properly, discard accurately, collect everything," Jul. 1, 2020. [Online]. Available: https://www.bangkokbiznews.com/health/887506',
        """@misc{bangkokbiz2020,
  author = {{Bangkok Biz News}},
  title  = {Mae {Chan} waste model: Sort properly, discard accurately, collect everything},
  year   = {2020},
  month  = {Jul.},
  day    = {1},
  url    = {https://www.bangkokbiznews.com/health/887506}
}""",
    ),
    (
        "liu2016",
        'W. Liu, D. Anguelov, D. Erhan, C. Szegedy, S. Reed, C.-Y. Fu, and A. C. Berg, "SSD: Single shot multibox detector," in Proc. Eur. Conf. Comput. Vis. (ECCV), 2016, pp. 21-37. [Online]. Available: https://doi.org/10.1007/978-3-319-46448-0_2',
        """@inproceedings{liu2016,
  author    = {Liu, Wei and Anguelov, Dragomir and Erhan, Dumitru and Szegedy, Christian and Reed, Scott and Fu, Cheng-Yang and Berg, Alexander C.},
  title     = {{SSD}: Single shot multibox detector},
  booktitle = {Computer Vision -- ECCV 2016},
  pages     = {21--37},
  publisher = {Springer},
  year      = {2016},
  doi       = {10.1007/978-3-319-46448-0_2},
  url       = {https://doi.org/10.1007/978-3-319-46448-0_2}
}""",
    ),
    (
        "lin2014",
        'T.-Y. Lin, M. Maire, S. Belongie, J. Hays, P. Perona, D. Ramanan, P. Dollár, and C. L. Zitnick, "Microsoft COCO: Common objects in context," in Proc. Eur. Conf. Comput. Vis. (ECCV), 2014, pp. 740-755. [Online]. Available: https://doi.org/10.1007/978-3-319-10602-1_48',
        """@inproceedings{lin2014,
  author    = {Lin, Tsung-Yi and Maire, Michael and Belongie, Serge and Hays, James and Perona, Pietro and Ramanan, Deva and Doll{\\'a}r, Piotr and Zitnick, C. Lawrence},
  title     = {Microsoft {COCO}: Common objects in context},
  booktitle = {Computer Vision -- ECCV 2014},
  pages     = {740--755},
  publisher = {Springer},
  year      = {2014},
  doi       = {10.1007/978-3-319-10602-1_48},
  url       = {https://doi.org/10.1007/978-3-319-10602-1_48}
}""",
    ),
    (
        "tiyajamorn2019",
        'P. Tiyajamorn, P. Lorprasertkul, R. Assabumrungrat, W. Poomarin, and R. Chancharoen, "Automatic trash classification using convolutional neural network machine learning," in Proc. IEEE Int. Conf. Cybern. Intell. Syst. (CIS) and IEEE Conf. Robot., Autom. Mechatronics (RAM), 2019, pp. 71-76. [Online]. Available: https://doi.org/10.1109/CIS-RAM47153.2019.9095775',
        """@inproceedings{tiyajamorn2019,
  author    = {Tiyajamorn, Pongsathorn and Lorprasertkul, Patsorn and Assabumrungrat, Rawin and Poomarin, Wanchat and Chancharoen, Ratchatin},
  title     = {Automatic trash classification using convolutional neural network machine learning},
  booktitle = {2019 IEEE International Conference on Cybernetics and Intelligent Systems (CIS) and IEEE Conference on Robotics, Automation and Mechatronics (RAM)},
  pages     = {71--76},
  year      = {2019},
  doi       = {10.1109/CIS-RAM47153.2019.9095775},
  url       = {https://doi.org/10.1109/CIS-RAM47153.2019.9095775}
}""",
    ),
    (
        "torralba2011",
        'A. Torralba and A. A. Efros, "Unbiased look at dataset bias," in Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR), 2011, pp. 1521-1528. [Online]. Available: https://doi.org/10.1109/CVPR.2011.5995347',
        """@inproceedings{torralba2011,
  author    = {Torralba, Antonio and Efros, Alexei A.},
  title     = {Unbiased look at dataset bias},
  booktitle = {Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)},
  pages     = {1521--1528},
  year      = {2011},
  doi       = {10.1109/CVPR.2011.5995347},
  url       = {https://doi.org/10.1109/CVPR.2011.5995347}
}""",
    ),
    (
        "recht2019",
        'B. Recht, R. Roelofs, L. Schmidt, and V. Shankar, "Do ImageNet classifiers generalize to ImageNet?," in Proc. Int. Conf. Mach. Learn. (ICML), vol. 97, 2019, pp. 5389-5400. [Online]. Available: https://proceedings.mlr.press/v97/recht19a.html',
        """@inproceedings{recht2019,
  author    = {Recht, Benjamin and Roelofs, Rebecca and Schmidt, Ludwig and Shankar, Vaishaal},
  title     = {Do {ImageNet} classifiers generalize to {ImageNet}?},
  booktitle = {Proc. 36th Int. Conf. Mach. Learn. (ICML)},
  volume    = {97},
  pages     = {5389--5400},
  year      = {2019},
  url       = {https://proceedings.mlr.press/v97/recht19a.html}
}""",
    ),
    (
        "taori2020",
        'R. Taori, A. Dave, V. Shankar, N. Carlini, B. Recht, and L. Schmidt, "Measuring robustness to natural distribution shifts in image classification," in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 33, 2020, pp. 18583-18599. [Online]. Available: https://arxiv.org/abs/2007.00644',
        """@inproceedings{taori2020,
  author    = {Taori, Rohan and Dave, Achal and Shankar, Vaishaal and Carlini, Nicholas and Recht, Benjamin and Schmidt, Ludwig},
  title     = {Measuring robustness to natural distribution shifts in image classification},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {33},
  pages     = {18583--18599},
  year      = {2020},
  url       = {https://arxiv.org/abs/2007.00644}
}""",
    ),
    (
        "yang2016",
        'M. Yang and G. Thung, "Classification of trash for recyclability status," CS229 Project Report, Stanford Univ., Stanford, CA, USA, 2016. [Online]. Available: https://cs229.stanford.edu/proj2016/report/ThungYang-ClassificationOfTrashForRecyclabilityStatus-report.pdf',
        """@techreport{yang2016,
  author      = {Yang, Mindy and Thung, Gary},
  title       = {Classification of trash for recyclability status},
  institution = {Stanford University},
  type        = {CS229 Project Report},
  year        = {2016},
  url         = {https://cs229.stanford.edu/proj2016/report/ThungYang-ClassificationOfTrashForRecyclabilityStatus-report.pdf}
}""",
    ),
    (
        "kumsetty2022",
        'N. V. Kumsetty, A. B. Nekkare, and S. Kamath, "TrashBox: Trash detection and classification using quantum transfer learning," in Proc. 31st Conf. Open Innovations Assoc. (FRUCT), 2022, pp. 125-130. [Online]. Available: https://doi.org/10.23919/FRUCT54823.2022.9770922',
        """@inproceedings{kumsetty2022,
  author    = {Kumsetty, Nikhil Venkat and Nekkare, Amogh Bhat and Kamath, Sowmya},
  title     = {{TrashBox}: Trash detection and classification using quantum transfer learning},
  booktitle = {Proc. 31st Conf. Open Innovations Assoc. (FRUCT)},
  pages     = {125--130},
  year      = {2022},
  doi       = {10.23919/FRUCT54823.2022.9770922},
  url       = {https://doi.org/10.23919/FRUCT54823.2022.9770922}
}""",
    ),
    (
        "single2023",
        'S. Single, S. Iranmanesh, and R. Raad, "RealWaste: A novel real-life data set for landfill waste classification using deep learning," Information, vol. 14, no. 12, p. 633, 2023. [Online]. Available: https://doi.org/10.3390/info14120633',
        """@article{single2023,
  author  = {Single, Sam and Iranmanesh, Saeid and Raad, Raad},
  title   = {{RealWaste}: A novel real-life data set for landfill waste classification using deep learning},
  journal = {Information},
  volume  = {14},
  number  = {12},
  pages   = {633},
  year    = {2023},
  doi     = {10.3390/info14120633},
  url     = {https://doi.org/10.3390/info14120633}
}""",
    ),
    (
        "yudin2024",
        'D. Yudin, N. Zakharenko, A. Smetanin, R. Filonov, M. Kichik, V. Kuznetsov, D. Larichev, E. Gudov, S. Budennyy, and A. Panov, "Hierarchical waste detection with weakly supervised segmentation in images from recycling plants," Eng. Appl. Artif. Intell., vol. 128, p. 107542, 2024. [Online]. Available: https://doi.org/10.1016/j.engappai.2023.107542',
        """@article{yudin2024,
  author  = {Yudin, Dmitry and Zakharenko, Nikita and Smetanin, Artem and Filonov, Roman and Kichik, Margarita and Kuznetsov, Vladislav and Larichev, Dmitry and Gudov, Evgeny and Budennyy, Semen and Panov, Aleksandr},
  title   = {Hierarchical waste detection with weakly supervised segmentation in images from recycling plants},
  journal = {Engineering Applications of Artificial Intelligence},
  volume  = {128},
  pages   = {107542},
  year    = {2024},
  doi     = {10.1016/j.engappai.2023.107542},
  url     = {https://doi.org/10.1016/j.engappai.2023.107542}
}""",
    ),
    (
        "promboonruang2024",
        'S. Promboonruang, T. Boonrod, and Y. Ratchatawetchakul, "Efficient waste detection and classification based on YOLOv5 models," Eng. Access, vol. 10, no. 1, pp. 51-58, 2024. [Online]. Available: https://doi.org/10.14456/mijet.2024.7',
        """@article{promboonruang2024,
  author  = {Promboonruang, Suksun and Boonrod, Thummarat and Ratchatawetchakul, Yongyut},
  title   = {Efficient waste detection and classification based on {YOLOv5} models},
  journal = {Engineering Access},
  volume  = {10},
  number  = {1},
  pages   = {51--58},
  year    = {2024},
  doi     = {10.14456/mijet.2024.7},
  url     = {https://doi.org/10.14456/mijet.2024.7}
}""",
    ),
    (
        "sandler2018",
        'M. Sandler, A. Howard, M. Zhu, A. Zhmoginov, and L.-C. Chen, "MobileNetV2: Inverted residuals and linear bottlenecks," in Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR), 2018, pp. 4510-4520. [Online]. Available: https://doi.org/10.1109/CVPR.2018.00474',
        """@inproceedings{sandler2018,
  author    = {Sandler, Mark and Howard, Andrew and Zhu, Menglong and Zhmoginov, Andrey and Chen, Liang-Chieh},
  title     = {{MobileNetV2}: Inverted residuals and linear bottlenecks},
  booktitle = {Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)},
  pages     = {4510--4520},
  year      = {2018},
  doi       = {10.1109/CVPR.2018.00474},
  url       = {https://doi.org/10.1109/CVPR.2018.00474}
}""",
    ),
    (
        "howard2019",
        'A. Howard, M. Sandler, G. Chu, L.-C. Chen, B. Chen, M. Tan, W. Wang, Y. Zhu, R. Pang, V. Vasudevan, Q. V. Le, and H. Adam, "Searching for MobileNetV3," in Proc. IEEE/CVF Int. Conf. Comput. Vis. (ICCV), 2019, pp. 1314-1324. [Online]. Available: https://doi.org/10.1109/ICCV.2019.00140',
        """@inproceedings{howard2019,
  author    = {Howard, Andrew and Sandler, Mark and Chu, Grace and Chen, Liang-Chieh and Chen, Bo and Tan, Mingxing and Wang, Weijun and Zhu, Yukun and Pang, Ruoming and Vasudevan, Vijay and Le, Quoc V. and Adam, Hartwig},
  title     = {Searching for {MobileNetV3}},
  booktitle = {Proc. IEEE/CVF Int. Conf. Comput. Vis. (ICCV)},
  pages     = {1314--1324},
  year      = {2019},
  doi       = {10.1109/ICCV.2019.00140},
  url       = {https://doi.org/10.1109/ICCV.2019.00140}
}""",
    ),
    (
        "carney2020",
        'M. Carney, B. Webster, I. Alvarado, K. Phillips, N. Howell, J. Griffith, J. Jongejan, A. Pitaru, and A. Chen, "Teachable Machine: Approachable web-based tool for exploring machine learning classification," in Ext. Abstr. CHI Conf. Hum. Factors Comput. Syst., 2020, pp. 1-8. [Online]. Available: https://doi.org/10.1145/3334480.3382839',
        """@inproceedings{carney2020,
  author    = {Carney, Michelle and Webster, Barron and Alvarado, Irene and Phillips, Kyle and Howell, Noura and Griffith, Jordan and Jongejan, Jonas and Pitaru, Amit and Chen, Alexander},
  title     = {{Teachable Machine}: Approachable web-based tool for exploring machine learning classification},
  booktitle = {Extended Abstracts of the 2020 CHI Conference on Human Factors in Computing Systems},
  pages     = {1--8},
  year      = {2020},
  doi       = {10.1145/3334480.3382839},
  url       = {https://doi.org/10.1145/3334480.3382839}
}""",
    ),
    (
        "radford2021",
        'A. Radford, J. W. Kim, C. Hallacy, A. Ramesh, G. Goh, S. Agarwal, G. Sastry, A. Askell, P. Mishkin, J. Clark, G. Krueger, and I. Sutskever, "Learning transferable visual models from natural language supervision," in Proc. Int. Conf. Mach. Learn. (ICML), vol. 139, 2021, pp. 8748-8763. [Online]. Available: https://proceedings.mlr.press/v139/radford21a.html',
        """@inproceedings{radford2021,
  author    = {Radford, Alec and Kim, Jong Wook and Hallacy, Chris and Ramesh, Aditya and Goh, Gabriel and Agarwal, Sandhini and Sastry, Girish and Askell, Amanda and Mishkin, Pamela and Clark, Jack and Krueger, Gretchen and Sutskever, Ilya},
  title     = {Learning transferable visual models from natural language supervision},
  booktitle = {Proc. 38th Int. Conf. Mach. Learn. (ICML)},
  volume    = {139},
  pages     = {8748--8763},
  year      = {2021},
  url       = {https://proceedings.mlr.press/v139/radford21a.html}
}""",
    ),
    (
        "zhai2023",
        'X. Zhai, B. Mustafa, A. Kolesnikov, and L. Beyer, "Sigmoid loss for language image pre-training," in Proc. IEEE/CVF Int. Conf. Comput. Vis. (ICCV), 2023, pp. 11975-11986. [Online]. Available: https://doi.org/10.1109/ICCV51070.2023.01100',
        """@inproceedings{zhai2023,
  author    = {Zhai, Xiaohua and Mustafa, Basil and Kolesnikov, Alexander and Beyer, Lucas},
  title     = {Sigmoid loss for language image pre-training},
  booktitle = {Proc. IEEE/CVF Int. Conf. Comput. Vis. (ICCV)},
  pages     = {11975--11986},
  year      = {2023},
  doi       = {10.1109/ICCV51070.2023.01100},
  url       = {https://doi.org/10.1109/ICCV51070.2023.01100}
}""",
    ),
    (
        "zhou2022",
        'K. Zhou, J. Yang, C. C. Loy, and Z. Liu, "Learning to prompt for vision-language models," Int. J. Comput. Vis., vol. 130, no. 9, pp. 2337-2348, 2022. [Online]. Available: https://doi.org/10.1007/s11263-022-01653-1',
        """@article{zhou2022,
  author  = {Zhou, Kaiyang and Yang, Jingkang and Loy, Chen Change and Liu, Ziwei},
  title   = {Learning to prompt for vision-language models},
  journal = {International Journal of Computer Vision},
  volume  = {130},
  number  = {9},
  pages   = {2337--2348},
  year    = {2022},
  doi     = {10.1007/s11263-022-01653-1},
  url     = {https://doi.org/10.1007/s11263-022-01653-1}
}""",
    ),
    (
        "lipton2018",
        'Z. Lipton, Y.-X. Wang, and A. Smola, "Detecting and correcting for label shift with black box predictors," in Proc. Int. Conf. Mach. Learn. (ICML), vol. 80, 2018, pp. 3122-3130. [Online]. Available: https://proceedings.mlr.press/v80/lipton18a.html',
        """@inproceedings{lipton2018,
  author    = {Lipton, Zachary and Wang, Yu-Xiang and Smola, Alexander},
  title     = {Detecting and correcting for label shift with black box predictors},
  booktitle = {Proc. 35th Int. Conf. Mach. Learn. (ICML)},
  volume    = {80},
  pages     = {3122--3130},
  year      = {2018},
  url       = {https://proceedings.mlr.press/v80/lipton18a.html}
}""",
    ),
    (
        "mcnemar1947",
        'Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," Psychometrika, vol. 12, no. 2, pp. 153-157, 1947. [Online]. Available: https://doi.org/10.1007/BF02295996',
        """@article{mcnemar1947,
  author  = {McNemar, Quinn},
  title   = {Note on the sampling error of the difference between correlated proportions or percentages},
  journal = {Psychometrika},
  volume  = {12},
  number  = {2},
  pages   = {153--157},
  year    = {1947},
  doi     = {10.1007/BF02295996},
  url     = {https://doi.org/10.1007/BF02295996}
}""",
    ),
]

REF_NUM = {key: i + 1 for i, (key, _, _) in enumerate(REFS)}


def format_ieee_nums(nums):
    """Format sorted citation numbers cleanly in IEEE style, e.g. [7]-[9] or [1], [2]."""
    nums = sorted(set(nums))
    if len(nums) >= 3 and nums[-1] - nums[0] == len(nums) - 1:
        return f"[{nums[0]}]–[{nums[-1]}]"
    return ", ".join(f"[{n}]" for n in nums)


def render_docx_text(raw: str, blind: bool = False) -> str:
    def repl_cite(m):
        keys = [k.strip() for k in m.group(1).split(",")]
        return format_ieee_nums([REF_NUM[k] for k in keys])

    def repl_ref(m):
        return DOCX_REF_MAP.get(m.group(1).strip(), m.group(1).strip())

    s = re.sub(r"@cite\{([^}]+)\}", repl_cite, raw)
    s = re.sub(r"@ref\{([^}]+)\}", repl_ref, s)
    if blind:
        s = s.replace("https://nongtawiset.web.app/?model=clip", "[Anonymized URL]")
        s = s.replace("Nong Ta Wiset", "[Anonymized Kiosk System]")
        s = s.replace("Waste Hom Boon project", "[Anonymized Community Waste Project]")
        s = s.replace("live photos from Mae Chan kiosks", "live photos from partner municipal kiosks")
        s = s.replace("live Mae Chan field photos", "live partner-kiosk field photos")
        s = s.replace("live Mae Chan field captures", "live partner-kiosk field captures")
    return s


def _docx_math_unicode(expr: str) -> str:
    expr = re.sub(r"\\mathrm\{e\}\{([^}]+)\}", r"\\mathrm{e}\1", expr)
    repls = [
        (r"\times", "×"),
        (r"\tau", "τ"),
        (r"\ge", "≥"),
        (r"\le", "≤"),
        (r"\pm", "±"),
        (r"\rightarrow", "→"),
        (r"\cdot", "·"),
        (r"\in", "∈"),
        (r"\approx", "≈"),
        (r"\|", "‖"),
        (r"\{", "{"),
        (r"\}", "}"),
    ]
    out = expr
    for src, dst in repls:
        out = out.replace(src, dst)
    return out


def _add_math_piece(p, token_str: str, size_pt=12, bold=False, italic=False, subscript=False, color_rgb=(0, 0, 0)):
    for tok in re.findall(r"[A-Za-zτ]+|[^A-Za-zτ]+", token_str):
        is_var = bool(re.fullmatch(r"[A-Za-zτ]+", tok)) and tok not in ("e", "cos") or (tok == "e" and subscript)
        # Keep 'e' italic as embedding/scientific notation unless preceded by '\mathrm{e}' handled separately
        if tok in ("A", "Z") or len(tok) == 1 and tok.isalpha() or tok == "τ":
            is_var = True
        run = p.add_run(tok)
        set_run_font(run, size_pt=size_pt, bold=bold, italic=(italic or is_var), color_rgb=color_rgb)
        if subscript:
            run.font.subscript = True


def add_formatted_runs(p, raw: str, size_pt=12, bold=False, italic=False, color_rgb=(0, 0, 0), blind=False):
    """Render @cite/@ref markers and italicize math variables / bold vectors wrapped in $...$ cleanly for Word."""
    resolved = render_docx_text(raw, blind=blind)
    parts = re.split(r"(\$[^$]+\$)", resolved)
    for part in parts:
        if not part:
            continue
        if part.startswith("$") and part.endswith("$"):
            inner = _docx_math_unicode(part[1:-1])
            # Handle explicit \mathrm{e} (scientific notation) and \mathbf{e}_i / _{i+1}
            sub_parts = re.split(r"(\\mathrm\{[^}]+\}|\\mathbf\{[^}]+\}(?:_\{[^}]+\}|_[A-Za-z0-9]+)?|_[A-Za-z0-9]+|_\{[^}]+\})", inner)
            for sp in sub_parts:
                if not sp:
                    continue
                m_rm = re.fullmatch(r"\\mathrm\{([^}]+)\}", sp)
                if m_rm:
                    r = p.add_run(m_rm.group(1))
                    set_run_font(r, size_pt=size_pt, bold=bold, italic=italic, color_rgb=color_rgb)
                    continue
                m_bf = re.fullmatch(r"\\mathbf\{([^}]+)\}(?:_\{([^}]+)\}|_([A-Za-z0-9]+))?", sp)
                if m_bf:
                    r_v = p.add_run(m_bf.group(1))
                    set_run_font(r_v, size_pt=size_pt, bold=True, italic=False, color_rgb=color_rgb)
                    sub_txt = m_bf.group(2) or m_bf.group(3)
                    if sub_txt:
                        _add_math_piece(p, sub_txt, size_pt=size_pt, bold=bold, italic=italic, subscript=True, color_rgb=color_rgb)
                    continue
                m_sub = re.fullmatch(r"_\{([^}]+)\}|_([A-Za-z0-9]+)", sp)
                if m_sub:
                    sub_txt = m_sub.group(1) or m_sub.group(2)
                    _add_math_piece(p, sub_txt, size_pt=size_pt, bold=bold, italic=italic, subscript=True, color_rgb=color_rgb)
                    continue
                _add_math_piece(p, sp, size_pt=size_pt, bold=bold, italic=italic, subscript=False, color_rgb=color_rgb)
        else:
            run = p.add_run(part)
            set_run_font(run, size_pt=size_pt, bold=bold, italic=italic, color_rgb=color_rgb)


def render_latex_text(raw: str) -> str:
    def repl_cite(m):
        keys = ",".join(k.strip() for k in m.group(1).split(","))
        return rf"\cite{{{keys}}}"

    def repl_ref(m):
        key = m.group(1).strip()
        if key.startswith("eq:"):
            return rf"(\ref{{{key}}})"
        if key.startswith("tab:"):
            return rf"Table~\ref{{{key}}}"
        if key.startswith("fig:"):
            return rf"Fig.~\ref{{{key}}}"
        return rf"\ref{{{key}}}"

    # Split out inline math segments first so math tokens stay intact
    segments = re.split(r"(\$[^$]+\$|@(?:cite|ref)\{[^}]+\})", raw)
    rendered = []
    for seg in segments:
        if seg.startswith("$") and seg.endswith("$"):
            rendered.append(seg)
            continue
        if seg.startswith("@cite{") or seg.startswith("@ref{"):
            s = re.sub(r"@cite\{([^}]+)\}", repl_cite, seg)
            s = re.sub(r"@ref\{([^}]+)\}", repl_ref, s)
            rendered.append(s)
            continue
        s = seg.replace("{}", r"\{\}")
        s = s.replace("&", r"\&").replace("%", r"\%").replace("#", r"\#").replace("_", r"\_").replace("~", r"\textasciitilde{}")
        s = s.replace("×", r"$\times$")
        s = s.replace(">=", r"$\ge$").replace("±", r"$\pm$").replace("–", "--").replace("->", r"$\rightarrow$")
        s = re.sub(r"(https?://[^\s)]+)", r"\\url{\1}", s)
        rendered.append(s)
    return "".join(rendered)


TITLE = "Cross-Dataset Evaluation and Few-Shot CLIP Adaptation for Browser-Based Community Waste-Sorting Kiosks"

ABSTRACT = (
    "Community waste-sorting kiosks often use classifiers trained on public datasets whose cameras and backgrounds differ "
    "from actual stations. In this study, we evaluated object leakage and cross-dataset domain shift across AlphaTrash "
    "(5,691 images), TrashNet (2,527 images; 4 shared non-glass classes, 2,026 images), and RealWaste (4,752 images; 5 classes). "
    "We compared frozen MobileNetV2, zero-shot CLIP ViT-B/32, and CLIP linear probes trained on $k = 10$ or $50$ on-site "
    "images per class. Checking AlphaTrash revealed 439 copy-suffixed files and near-duplicate items across splits. Using "
    "object-disjoint GroupKFold ($n = 997$ objects, cosine $\\ge 0.85$) lowered MobileNetV2 balanced accuracy from 94.0% to "
    "86.9%. On unseen datasets, the deployed application dropped from 96.0% to 35.5–38.6%, while zero-shot CLIP reached "
    "60.9–72.8% (76.0–87.4% bin accuracy). Offline CLIP linear probes trained on 50 on-site images per class achieved "
    "82.4–86.5% (93.2–93.8% bin accuracy), whereas mixing AlphaTrash reduced accuracy in all settings (McNemar $p < .001$). "
    "An 8-bit CLIP encoder (89.1 MB) runs in 137.1 ms in browser WebAssembly inside a standby PWA with CI/CD checks. "
    "Kiosks should start with zero-shot CLIP and collect 50 local images per class rather than mixing mismatched public datasets."
)

KEYWORDS = ["waste classification", "domain shift", "object leakage", "vision-language model", "software engineering for AI"]

INTRO_PARAS = [
    (
        "Thailand generated 27.20 million tonnes of municipal solid waste in 2024, up from 26.95 million tonnes in 2023 "
        "(about 74,500 tonnes per day) @cite{pcd2025}. Of the 2023 volume, 9.31 million tonnes were separated for recovery "
        "and 7.47 million tonnes ended up at improper disposal sites @cite{pcd2024}. Source sorting at community drop-off "
        "points can cut disposal loads; Mae Chan Municipality in Chiang Rai reduced daily waste collection from 16 tonnes "
        "to 6 tonnes after enforcing strict bin separation @cite{bangkokbiz2020}, though residents still need quick, "
        "reliable guidance on which bin matches each item."
    ),
    (
        "We built Nong Ta Wiset under the Waste Hom Boon project as a browser-based sorting kiosk that runs inference on "
        "the local device with minimal cloud dependency. An initial prototype using SSD-MobileNet @cite{liu2016} trained on "
        "Microsoft COCO @cite{lin2014} lacked waste classes, selecting the right bin on 7.1% of the 849-image AlphaTrash "
        "test split and producing any detection on only 13.5%. Retraining on AlphaTrash @cite{tiyajamorn2019} raised test "
        "accuracy to 96.0%, yet single-dataset test scores can hide two problems: training and test folders come from the "
        "same camera box with near-duplicate rotated shots of the same physical piece across splits, and moving the trained "
        "weights to a different station triggers dataset bias and domain shift @cite{torralba2011,recht2019,taori2020}. "
        "For low-cost browser kiosks without GPUs, we test a two-stage workflow starting with 8-bit zero-shot CLIP on day "
        "one followed by offline linear-probe adaptation on small on-site image batches, alongside WebAssembly latency and "
        "hazardous safety-net false-alarm measurements."
    ),
]

INTRO_RQS = [
    ("RQ1 (Object Leakage)", "By how many percentage points does sharing identical physical items across train and test splits inflate AlphaTrash accuracy?"),
    ("RQ2 (Domain Shift)", "How much accuracy do AlphaTrash-trained models lose on unseen waste datasets, and how does CLIP compare against MobileNetV2?"),
    ("RQ3 (On-Site Data & Mixing)", "How well does a CLIP linear probe adapt using 10 or 50 on-site photos per class, and does keeping AlphaTrash in the training set help or hurt?"),
]

RELATED_PARAS = [
    (
        "Published waste image benchmarks differ substantially in camera setup, background, and region. TrashNet "
        "@cite{yang2016} consists of 2,527 single-object photos placed on white poster board across six categories. "
        "TrashBox @cite{kumsetty2022} compiled 17,785 web and field images adding e-waste and medical waste, RealWaste "
        "@cite{single2023} photographed 4,752 items across nine classes at an Australian sorting facility under varied "
        "lighting, and WaRP @cite{yudin2024} collected over 10,000 conveyor-belt frames from industrial recycling plants. "
        "In Thailand, AlphaTrash @cite{tiyajamorn2019} captured 5,691 images across five waste classes inside an enclosed "
        "Raspberry Pi camera box. Although these papers report 89–96% within-dataset accuracy, they do not audit whether "
        "multi-angle frames of the same physical item cross split boundaries or evaluate transfer to an unseen station (@ref{tab:studies})."
    ),
    (
        "Object detectors such as YOLOv5 are common on conveyor belts and floor piles where overlapping items need "
        "bounding-box localization; Promboonruang et al. @cite{promboonruang2024} trained YOLOv5s, YOLOv5m, and YOLOv5x "
        "on 2,295 images across four waste classes and obtained up to 0.41 mAP. For community drop-off stations, detector "
        "pipelines require manual bounding-box labels over thousands of local images and are rarely tested outside the "
        "original collection site. When residents hold one item inside a center guide frame at a kiosk, single-item "
        "classification removes bounding-box annotation and lets a pre-trained vision-language encoder run zero-shot "
        "sorting on day one while supporting direct cross-site and 8-bit quantized benchmarking."
    ),
    (
        "Running inside standard kiosk browsers without GPUs also restricts backbone size. MobileNetV2 @cite{sandler2018} "
        "and MobileNetV3 @cite{howard2019} execute fast on CPU and underpin browser tools such as Teachable Machine "
        "@cite{carney2020}, though ImageNet-trained CNN features easily memorize studio lighting and box backgrounds. "
        "Vision-language encoders such as CLIP @cite{radford2021} and SigLIP @cite{zhai2023} align visual features with "
        "text descriptions learned from web-scale image-text pairs. Adapting a frozen encoder via linear probing or prompt "
        "tuning instead of full fine-tuning @cite{zhou2022} reduces overfitting on 10–50 local images per class, whereas "
        "combining mismatched public datasets during adaptation risks label shift @cite{lipton2018} whenever sites assign "
        "items to different waste categories."
    ),
]

TABLE1_ROWS = [
    ["Yang & Thung (2016) @cite{yang2016}", "TrashNet (2,527)", "SVM / CNN", "No", "No", "No"],
    ["Tiyajamorn et al. (2019) @cite{tiyajamorn2019}", "AlphaTrash TH (5,691)", "CNN (RPi)", "No", "No", "Single box"],
    ["Kumsetty et al. (2022) @cite{kumsetty2022}", "TrashBox (17,785)", "ResNet / VGG", "No", "No", "Server / GPU"],
    ["Single et al. (2023) @cite{single2023}", "RealWaste (4,752)", "InceptionV3 / MNV2", "No", "No", "Offline lab"],
    ["Yudin et al. (2024) @cite{yudin2024}", "WaRP (10,000+)", "H-YC Segmentation", "Conveyor frame", "No", "Plant GPU"],
    ["Promboonruang et al. (2024) @cite{promboonruang2024}", "Custom 4-class (2,295)", "YOLOv5s / m / x", "No", "No", "Offline detection"],
    ["This study (2026)", "AlphaTrash + TrashNet + RealWaste", "MobileNetV2 vs. CLIP ViT-B/32", "Yes (GroupKFold, 997)", "Yes (3 domains)", "Yes ($k = 0,10,50$ + INT8 ONNX)"],
]

HYPOTHESES = [
    ("H1", "Object-disjoint splitting yields lower accuracy than random splitting on AlphaTrash."),
    ("H2", "Classifiers trained on AlphaTrash drop sharply when tested on unseen TrashNet and RealWaste photos."),
    ("H3", "CLIP outperforms MobileNetV2 across domain shifts in both zero-shot and few-shot tests."),
    ("H4", "Training jointly on AlphaTrash and on-site photos outperforms training on small on-site batches alone."),
]

RESEARCH_GAPS = (
    "@ref{tab:studies} highlights three unaddressed gaps in the waste-classification literature: object-level leakage "
    "across random splits is not audited (RQ1/H1), cross-dataset transfer of browser-sized models outside single camera "
    "boxes is not measured (RQ2/H2–H3), and the effect of mixing public source data with small target-site batches, "
    "together with browser WebAssembly latency and hazardous false-alarm rates, remains untested (RQ3/H4). To evaluate "
    "these factors, we formulated four hypotheses (@ref{fig:framework}):"
)

METHODS_3_1 = (
    "We aligned three public benchmarks totaling 12,970 waste images to span distinct capture environments: AlphaTrash "
    "(5,691 images from an enclosed Thai camera box), TrashNet (2,527 single-item white-background lab photos), and "
    "RealWaste (4,752 photos from an Australian sorting facility). Labels were mapped onto a five-class taxonomy: plastic, metal, paper (including cardboard), "
    "organic (food scraps and plants), and general waste (TrashNet trash plus RealWaste textiles and miscellaneous items). "
    "Since AlphaTrash omits glass, glass images were excluded from shared balanced accuracy so every dataset used matching "
    "labels, leaving five shared classes on AlphaTrash (5,691 images) and RealWaste (4,752 images) and four shared non-glass "
    "classes on TrashNet ($n = 2,026$ images, which has no organic class). For bin-level routing, glass remained included "
    "with plastic, metal, and paper under the recycling bin, while organic and general items mapped to the general bin."
)

METHODS_3_2 = (
    "Inspecting the AlphaTrash folders turned up 439 files suffixed with '- Copy', and even after excluding copy filenames, "
    "95.8% of the original test images had cosine similarity $\\ge 0.90$ in CLIP embedding space to at least one training "
    "image. To prevent the same item from appearing in both folds, sequential frames were merged into one object cluster "
    "whenever adjacent L2-normalized CLIP embeddings $\\mathbf{e}_i$ and $\\mathbf{e}_{i+1}$ met criterion "
    "@ref{eq:cosine_group}, keeping every '- Copy' file in the cluster of its source frame:"
)

METHODS_3_2_POST = (
    "We picked $\\tau = 0.85$ as a conservative cutoff to catch multi-angle shots of the same piece, then checked sensitivity "
    "at a stricter cutoff ($\\tau = 0.90$). Passing at $\\tau = 0.85$ yielded $n = 997$ distinct objects (median two photos "
    "per object). We compared 5-fold GroupKFold against standard 5-fold StratifiedKFold."
)

METHODS_3_3_INTRO = (
    "We kept our comparison focused on models that can run locally inside low-cost kiosk browsers without a GPU. "
    "Four model rows appear in @ref{tab:cross_domain}, with the three cross-validated feature extractors plotted in @ref{fig:results}a:"
)

METHODS_3_3_ITEMS = [
    (
        "1) Frozen MobileNetV2 + Logistic Regression (and deployed Teachable Machine reference): MobileNetV2 (~3.5M parameters, "
        "frozen 1,280-dim global-average-pooled ImageNet features, L2 regularization $C = 100$) acts as the CNN linear-probe "
        "baseline because it uses the same backbone as Teachable Machine. We also tested the existing 6-class Teachable Machine "
        "app model (five waste classes plus 'no waste') on both unseen datasets."
    ),
    (
        "2) CLIP ViT-B/32 + Logistic Regression (Few-Shot Linear Probe): We froze the CLIP ViT-B/32 visual encoder (512-dim "
        "L2-normalized embeddings) and trained a single logistic regression head ($C = 10$). We chose ViT-B/32 over ViT-L/14 because "
        "quantizing it to 8-bit ONNX shrinks the encoder to 89.1 MB for browser use. Fitting only a linear probe avoids overfitting "
        "10–50 sample batches and can be refitted offline in seconds from exported local batches. Setting $C = 100$ for MobileNetV2 "
        "offsets its larger, unnormalized 1,280-dim feature norm, whereas $C = 10$ matches L2-normalized 512-dim CLIP embeddings; "
        "both constants were fixed a priori before cross-dataset evaluation and were not tuned on target test sets."
    ),
    (
        "3) Zero-Shot CLIP ViT-B/32: For six classes (the five shared classes plus glass for bin routing), we encoded 2–5 English "
        "descriptors per class across three prompt templates, L2-normalized and averaged the text vectors, and classified images "
        "by cosine similarity without local training data. For reproducibility, the prompt templates and class descriptors used "
        "are listed below:"
    ),
]

PROMPT_NOTES = [
    'Prompt templates (3): "a photo of {}", "a close-up photo of {}", and "a photo of {} for waste sorting".',
    'Plastic: "a plastic bottle", "plastic packaging", "clear plastic container"; Metal: "an aluminum drink can", "a metal tin can", "scrap metal"; Paper: "cardboard box", "paper sheets", "paper cup or carton".',
    'Glass: "a glass bottle", "a glass jar"; Organic: "food scraps", "fruit peels and leftovers"; General: "plastic snack wrapper bag", "styrofoam food container", "dirty tissue or general trash". For production deployment, the live kiosk also appends Hazardous ("a battery", "a lithium battery pack", "a spray aerosol can", "a light bulb or e-waste") and Background ("an empty table or plain wall with no trash", "a human hand or empty floor") classes.',
]

METHODS_3_4 = (
    "TrashNet and RealWaste served as unseen target stations under four regimes: (1) training on all AlphaTrash photos, "
    "(2) zero-shot CLIP, (3) on-site photos only with $k = 10$ or $50$ samples per class, and (4) AlphaTrash combined with $k$ on-site "
    "photos weighted $10\\times$ higher so the 5,691 AlphaTrash images would not swamp 50–250 local images when testing H4. "
    "Five random seeds were evaluated for regimes (3) and (4), reporting class-balanced accuracy (to prevent majority classes "
    "from dominating imbalanced benchmarks) and bin-level accuracy with "
    "2,000-resample bootstrap 95% confidence intervals and exact McNemar tests @cite{mcnemar1947} on paired predictions. "
    "Embeddings were extracted in Node.js via TensorFlow.js and transformers.js (ONNX), with model fitting and significance "
    "tests run in scikit-learn and SciPy; no human subjects or personal data appear in any dataset, so institutional ethics "
    "approval was not required."
)

METHODS_3_5_PARAS = [
    (
        "The Nong Ta Wiset web application implements these findings across five software subsystems (@ref{tab:se_arch}, @ref{fig:architecture}). "
        "Client-side inference runs behind a Strategy-pattern adapter (ai-vision.js) applying a fixed 72% center-focus crop "
        "across three browser backends: RecycleNet-Small (6.4 MB), a retrained Waste3Bin-v2 classifier (6.1 MB), and INT8 "
        "CLIP ViT-B/32 (89.1 MB). Keeping the 6.1–6.4 MB MobileNetV3-Small models alongside 89.1 MB INT8 CLIP lowers mobile "
        "download size and holds latency near 40 ms under $4\\times$ CPU throttling, while URL parameters (?model=clip) or "
        "in-app settings switch backends without altering UI code. Packaging the kiosk as an offline-first Progressive Web "
        "App (PWA) with versioned Service Worker caching (sw.js, retaining cached CLIP weights across updates) keeps sorting "
        "available during rural network outages. A standby Start/Stop gate (#startSystemOverlay and #stopSystemBtn) prevents "
        "idle camera draw while all live inference stays on-device; a toggleable dataset switch (enabled by default, opt-out) "
        "uploads only 224×224 center-cropped waste snapshots (no PII or video streams) to Firestore (dataset_samples) for "
        "offline Stage 2 linear-probe retraining."
    ),
    (
        "To filter empty frames and webcam jitter, app.js pairs a background-difference gate (9.5% pixel-change threshold "
        "inside a 70% center ROI) with a dual-level temporal voting state machine. Reaching at least four votes for the active "
        "bin inside a sliding 1,800 ms / 8-frame window (allowing up to three transient misses) triggers a 3–2–1 capture "
        "countdown, user confirmation, and a 4.5 s cooldown. Hazardous waste protection in CLIP mode combines RecycleNet's "
        "battery flag, local battery-code OCR (battery-ocr.js), and CLIP's hazardous prompt, whereas Waste3Bin-v2 applies a "
        "gated score >= 0.88, margin >= 0.45 override in the smartphone tier. Automated GitHub Actions CI/CD checks "
        "(test:rules and test:smoke) verify Firestore security rules and browser flows before deployment, and all evaluation "
        "and WebAssembly benchmark scripts reside under scripts/. Browser WebAssembly latencies and production false-alarm "
        "rates appear in Section @ref{sec:quant} (@ref{tab:quant})."
    ),
]

TABLE_SE_ROWS = [
    ["Pluggable inference adapter", "Strategy interface (?model=clip, 72% crop)", "Modularity & runtime swap"],
    ["Standby PWA & toggleable capture", "Offline ONNX/SW + Start/Stop + 224×224 crop export", "Availability, privacy & local data"],
    ["Empty gate & voting FSM", "9.5% ROI gate, 4/8 votes (1,800 ms), 3–2–1 timer", "Usability & jitter suppression"],
    ["Hazardous safety-net & OCR", "CLIP/battery OCR + score >= 0.88, margin >= 0.45", "Fault tolerance & bin safety"],
    ["Automated CI/CD quality gate", "GitHub Actions test:rules & test:smoke", "Maintainability & regression safety"],
]

RESULTS_4_1 = [
    (
        "Switching from random splits to object-disjoint 5-fold splits ($n = 997$ objects) lowered AlphaTrash accuracy for both "
        "models (@ref{tab:cross_domain}, @ref{fig:results}a). MobileNetV2 + LR fell 7.1 percentage points (from 94.0% to 86.9%), while CLIP + LR "
        "fell 4.1 points (from 94.9% to 90.8%). CLIP stayed ahead by a wide margin (480 vs. 257 uniquely correct images, "
        "McNemar $p < .001$). At the stricter $\\tau = 0.90$ threshold (2,043 clusters), the drop narrowed to 91.7% for "
        "MobileNetV2 and 93.2% for CLIP, confirming that $\\tau = 0.85$ captures multi-angle leakage conservatively (H1 supported)."
    ),
    (
        "Evaluating AlphaTrash-trained models on unseen sites produced larger declines (@ref{tab:cross_domain}): the deployed "
        "app dropped from 96.0% on the original AlphaTrash test split to 38.6% on TrashNet and 35.5% on RealWaste. Beyond "
        "inter-material confusion, it predicted 'no waste' on 14.6% of TrashNet images and 18.4% of RealWaste images, for "
        "example labeling 479 of 997 paper items in TrashNet as general waste and rejecting 440 of 847 organic items in "
        "RealWaste as empty background. Zero-shot CLIP needed no local photos yet scored 72.8% on TrashNet (87.4% bin accuracy) "
        "and 60.9% on RealWaste (76.0% bin accuracy). It beat every AlphaTrash-trained model on both unseen sites ($p < .001$), "
        "which supports H2 and H3."
    ),
]

TABLE2_ROWS = [
    ["Deployed App (AlphaTrash)", "–*", "–*", "38.6 [36.0–41.2] (Bin 43.2)", "35.5 [34.1–36.8] (Bin 44.5)"],
    ["MobileNetV2 + LR (AlphaTrash)", "94.0", "86.9 [86.0–87.8] (Bin 90.1)", "43.3 [40.8–45.8] (Bin 50.7)", "38.4 [37.0–39.7] (Bin 51.4)"],
    ["CLIP + LR (AlphaTrash)", "94.9", "90.8 [90.0–91.5] (Bin 93.1)", "51.9 [49.1–54.4] (Bin 61.3)", "50.8 [49.6–52.1] (Bin 60.0)"],
    ["Zero-Shot CLIP ViT-B/32", "–", "61.0 [59.7–62.4] (Bin 78.6)", "72.8 [70.2–75.2] (Bin 87.4)", "60.9 [59.6–62.2] (Bin 76.0)"],
]

RESULTS_4_2 = [
    (
        "Fitting CLIP linear probes directly on small target-site batches (@ref{tab:few_shot}, @ref{fig:results}b) surpassed "
        "zero-shot CLIP at $k = 10$ photos per class on both TrashNet (76.7 ± 0.9%) and RealWaste (72.1 ± 1.4%). At $k = 50$ "
        "photos per class, CLIP reached 86.5 ± 0.7% balanced accuracy on TrashNet (93.8% bin accuracy) and 82.4 ± 1.0% on "
        "RealWaste (93.2% bin accuracy), outperforming MobileNetV2 across all four settings ($p < .001$). Adding AlphaTrash "
        "to target training degraded CLIP in every run by 2.7 to 10.0 percentage points despite $10\\times$ local weighting "
        "(TrashNet $k=10$: $p = 1.9\\mathrm{e}{-21}$, $k=50$: $p = 1.8\\mathrm{e}{-5}$; RealWaste $k=10$: $p = 8.0\\mathrm{e}{-8}$, "
        "$k=50$: $p = 8.8\\mathrm{e}{-17}$), rejecting H4."
    ),
    (
        "Unlike the FP32 cross-seed benchmark in @ref{tab:few_shot}, two ablations using quantized INT8 CLIP embeddings on TrashNet "
        "(four shared non-glass classes, $n = 2,026$, seeds 0–4) checked whether these results were caused by regularization choice or "
        "unmatched classes. First, replacing the 5-class cached AlphaTrash subset ($n = 800$) with a class-set-matched 4-class subset ($n = 640$, dropping Organic) at $k = 10$ recovered only 0.1 points "
        "(74.3 ± 2.5% vs. 74.2 ± 2.4%), still 4.5 points below on-site-only training (78.8 ± 2.5%; per-seed exact McNemar median "
        "$p = 1.64\\mathrm{e}{-5}$, range $4.10\\mathrm{e}{-18}$ to 0.170), while matching at $k = 50$ when only 640 source images remain "
        "(85.7 ± 0.9% vs. 85.9 ± 0.9%). Second, sweeping regularization $C \\in \\{0.1, 1, 10, 100\\}$ showed stable accuracy around "
        "the fixed $C = 10$ choice at both $k = 10$ (75.4%, 76.7%, 78.8%, and 78.5%) and $k = 50$ (82.9%, 84.0%, 85.9%, and 86.2%, "
        "within 0.3 points of the highest value)."
    ),
]

TABLE3_ROWS = [
    ["MobileNetV2 (On-site photos only)", "64.8 ± 3.9", "75.9 ± 1.6", "61.6 ± 2.7", "73.5 ± 1.5"],
    ["CLIP (AlphaTrash + On-site $10\\times$)", "66.7 ± 2.2", "83.6 ± 1.3", "68.2 ± 1.5", "79.7 ± 0.5"],
    ["CLIP (On-site photos only)", "76.7 ± 0.9", "86.5 ± 0.7 (Bin 93.8)", "72.1 ± 1.4", "82.4 ± 1.0 (Bin 93.2)"],
]

RESULTS_4_2_ERROR = (
    "To diagnose class-level errors on the quantized INT8 CLIP encoder deployed in the kiosk, @ref{fig:confusion} plots "
    "row-normalized confusion matrices on two held-out sets. Under zero-shot inference on a balanced five-class AlphaTrash "
    "diagnostic subset ($n = 200$, 40 images per class; @ref{fig:confusion}a), INT8 CLIP scored 46.5% balanced accuracy (lower than "
    "its 61.0% balanced accuracy across all 5,691 images in @ref{tab:cross_domain} and 61.7% top-1 accuracy on the 849-image split "
    "in @ref{tab:quant}) because studio box lighting pulled metal (17.5%) into plastic (23/40 items) and organic items (10.0%) "
    "into general waste (32/40 items). On TrashNet evaluated across all five present material categories including glass "
    "(50-shot INT8 CLIP probe, held-out $n = 2,277$), the five-seed mean balanced accuracy reached 82.6 ± 0.2% (paper 86.2%, "
    "glass 84.4%, metal 84.3%, plastic 80.6%, general waste 77.7%), while the representative seed-42 matrix plotted in "
    "@ref{fig:confusion}b scored 82.4% (paper 83.3%, glass 86.7%, metal 81.4%, plastic 81.2%, general waste 79.3%; with "
    "128 of 947 paper items predicted as general waste and 47 of 432 plastic items as glass). Removing glass to match the "
    "four shared non-glass classes raised 50-shot INT8 CLIP balanced accuracy to 86.0% (plastic 87.8%, metal 89.9%, paper 86.1%, general 80.0%)."
)

RESULTS_4_3 = [
    (
        "To verify edge feasibility, we compared the 8-bit quantized CLIP ViT-B/32 visual encoder against FP32 and measured live "
        "single-thread ONNX Runtime Web (WebAssembly) latency inside HeadlessChrome 138 on a 20-thread Intel x64 Windows host over cached "
        "local weights (10 runs after 2 warmup passes; @ref{tab:quant}). Quantization shrank weights nearly fourfold from 352 MB to 89.1 MB, ran "
        "in 16.0 ms per image on Node.js CPU, and kept 0.96 cosine similarity to FP32 embeddings. On the original 849-image AlphaTrash test "
        "split (measured by top-1 accuracy rather than the 5-fold GroupKFold scores in @ref{tab:cross_domain}), accuracy dipped from 64.1% to 61.7% for zero-shot inference "
        "and from 96.2% to 93.4% for linear probing. In unthrottled Chromium WebAssembly ($1\\times$), INT8 CLIP initialized in 449.1 ms and inferred "
        "in 137.1 ± 1.9 ms per image (median 137.0 ms), comfortably fitting the 1,800 ms kiosk voting window, while RecycleNet-Small (6.4 MB) "
        "and Waste3Bin-v2 (6.1 MB) ran in 8.7 ± 0.3 ms and 8.2 ± 0.1 ms. Under $4\\times$ CPU-throttled mobile emulation, INT8 CLIP slowed to "
        "636.3 ± 15.2 ms per image (~1.6 FPS), whereas RecycleNet-Small and Waste3Bin-v2 stayed at 41.6 ± 1.5 ms and 40.1 ± 2.2 ms, directly "
        "supporting our dual-tier routing between fixed kiosks (CLIP INT8) and smartphones (MobileNetV3 extensions)."
    ),
    (
        "Testing the shipped production models on full TrashNet ($n = 2,527$, containing zero hazardous items) measured false-alarm "
        "rates in deployment. With logit scale 100, the 8-class zero-shot INT8 CLIP model reached 88.5% two-bin accuracy with "
        "1.50% (38/2,527) false background rejections and 6.89% (174/2,527) false hazardous calls, requiring an explicit user "
        "confirmation dialog before logging hazardous alerts. "
        "In the smartphone tier, RecycleNet-Small reached 95.9% two-bin accuracy with a 4.04% (102/2,527) batteryWarning false-alarm rate, while "
        "Waste3Bin-v2 reached 93.4% bin accuracy with 0.95% (24/2,527) raw false-hazardous predictions that dropped to 0.00% (0/2,527) under "
        "the gated safety-net threshold (score >= 0.88, margin >= 0.45)."
    ),
]

TABLE4_ROWS = [
    ["CLIP ViT-B/32 (FP32, Node.js)", "352 MB", "– (Cosine 1.00 Ref.)", "–", "–", "64.1% / 96.2%"],
    ["CLIP ViT-B/32 (INT8, Node.js)", "89.1 MB", "16.0 (Node CPU)", "–", "Cosine 0.96", "61.7% / 93.4%"],
    ["CLIP ViT-B/32 (INT8, Chrome WASM)", "89.1 MB", "137.1 ± 1.9 (med 137.0)", "636.3 ± 15.2 (med 635.0)", "449.1 / 548.2 ms", "Same quantized weights"],
    ["RecycleNet-Small (Chrome WASM)", "6.4 MB", "8.7 ± 0.3 (med 8.6)", "41.6 ± 1.5 (med 41.1)", "211.8 / 110.3 ms", "Outside 5-class benchmark"],
    ["Waste3Bin-v2 (Chrome WASM)", "6.1 MB", "8.2 ± 0.1 (med 8.2)", "40.1 ± 2.2 (med 39.9)", "48.6 / 91.5 ms", "Outside 5-class benchmark"],
]

DISCUSSION_PARAS = [
    (
        "Two separate mechanisms inflated the original AlphaTrash score. Multi-angle captures of identical items across random "
        "splits added 7.1 percentage points to MobileNetV2 balanced accuracy (supporting H1), while reliance on enclosed box "
        "lighting and background color caused the deployed classifier to drop from 96.0% to 35.5–38.6% on unseen sites and "
        "reject 14.6–18.4% of real waste items as empty frames (supporting H2). CLIP avoided most of this drop (supporting H3) "
        "because its visual encoder was trained on 400 million web image-text pairs rather than one sorting box."
    ),
    (
        "Rejecting H4 shows that 50 clean target-site photos per class outperform keeping 5,691 mismatched AlphaTrash photos "
        "in the training set. Label shift @cite{lipton2018} drives this gap: AlphaTrash general waste consists largely of foil "
        "snack wrappers and foam trays, whereas RealWaste general waste groups textiles and miscellaneous landfill debris. "
        "Removing AlphaTrash's unmatched Organic class at $k = 10$ recovered only 0.1 percentage points (74.3% vs. 74.2%, "
        "median per-seed $p = 1.64\\mathrm{e}{-5}$), indicating that visual domain shift and category-definition differences, "
        "rather than empty-class imbalance, pulled the linear boundary away from target classes even under $10\\times$ local weighting."
    ),
    (
        "Relative to earlier waste-sorting studies reporting 89–96% within-dataset accuracy on TrashNet @cite{yang2016}, "
        "AlphaTrash @cite{tiyajamorn2019}, RealWaste @cite{single2023}, and WaRP @cite{yudin2024}, or server-side GPU and "
        "bounding-box pipelines in TrashBox @cite{kumsetty2022} and YOLOv5 @cite{promboonruang2024}, enforcing object-disjoint "
        "splits lowered AlphaTrash linear-probe accuracy to 86.9% and exposed a 35.5–38.6% cross-site floor with 14.6–18.4% "
        "false empty-frame rejections. Zero-shot and 50-shot CLIP probes closed that gap to 82.4–86.5% balanced accuracy "
        "(93.2–93.8% bin accuracy) without bounding-box labels or server GPUs."
    ),
    (
        "The Nong Ta Wiset prototype (https://nongtawiset.web.app/?model=clip) implements this two-stage cycle directly in "
        "the browser. Tapping the standby Start button launches 8-bit zero-shot CLIP immediately with no prior local dataset "
        "(76.0–87.4% day-one bin accuracy), while smartphone users default to the 6.1–6.4 MB MobileNetV3 models and can switch "
        "to CLIP in settings. Leaving the toggleable dataset capture switch active (enabled by default, opt-out) accumulates "
        "224×224 cropped snapshots toward the ~250 verified images (50 per class) needed for offline Stage 2 linear-probe "
        "retraining (93.2–93.8% bin accuracy)."
    ),
    (
        "For benchmark authors, reporting object-disjoint splits and at least one unseen dataset alongside single-site "
        "accuracy prevents multi-angle photo overlap from masking overfitting. Municipal kiosk operators can deploy day-one "
        "zero-shot CLIP and refit a local linear probe once 50 clean crops per class accumulate, omitting mismatched public "
        "datasets from retraining. On the implementation side, unattended browser kiosks benefit from dual-tier CLIP and "
        "MobileNetV3 routing, sliding-window frame voting, gated safety-net margins (reducing TrashNet false hazardous alerts "
        "to 0.00%), and confirmation prompts on hazardous calls."
    ),
    (
        "Four constraints bound the current results. Cross-dataset evaluation used public repositories rather than live "
        "photos from Mae Chan kiosks. Sequential CLIP clustering ($\\tau = 0.85$) was not manually audited cluster by cluster "
        "or applied to TrashNet and RealWaste, leaving cluster-level significance testing on field batches and fine-tuned "
        "MobileNetV3 comparisons for follow-up work. Single-item center framing does not handle crowded sorting trays, where "
        "object detectors @cite{promboonruang2024} remain necessary. Finally, the measured WebAssembly latencies (8.2–137.1 ms "
        "at $1\\times$; 40.1–636.3 ms at $4\\times$) come from single-thread desktop Chromium 138 over cached weights; "
        "multi-threaded WASM with COOP/COEP headers, physical Android tablet benchmarks using live Mae Chan field captures, "
        "and SigLIP or prompt-tuning extensions @cite{zhai2023,zhou2022} remain next steps."
    ),
]

CONCLUSION_PARA = (
    "Single-dataset random splits make waste classifiers appear more reliable than they are in the field, hiding both "
    "object leakage (7.1 points on AlphaTrash for MobileNetV2) and domain overfitting (dropping the deployed model "
    "from 96.0% to 35.5–38.6% across unseen datasets). Across AlphaTrash, TrashNet, and RealWaste, 8-bit zero-shot CLIP "
    "supports day-one bin sorting (76.0–87.4% bin accuracy), and fitting a local linear probe on 50 clean on-site photos per "
    "class reaches 93.2–93.8% bin accuracy without mixing mismatched public data. On the engineering side, combining 89.1 MB "
    "INT8 CLIP (137.1 ms desktop WebAssembly) with lightweight MobileNetV3 fallbacks (0.00% gated false-hazardous rate on TrashNet), "
    "toggleable crop capture (enabled by default, opt-out), and CI/CD security-rule gates makes browser-based community kiosks "
    "practical without server GPUs. Future work will validate this workflow on live partner-kiosk photos and physical Android tablets."
)

ACK_PARA = (
    "This work is partly supported by the Social Innovation Driving Unit (SID) for Upper Northern Region 2, "
    "Innovation and Technology Transfer Institute, University of Phayao, Thailand, under grant UPITI-SID69.010. "
    "The authors used an AI-based writing assistant for language editing; all content remains the authors' responsibility. "
    "We also thank the creators of AlphaTrash, TrashNet, and RealWaste for releasing open datasets."
)

BIO_PARA = (
    "Chontipan Plengvittaya is affiliated with the School of Information and Communication Technology, "
    "University of Phayao, Phayao, Thailand. His research interests include applied artificial intelligence, computer vision, "
    "edge web applications, and software engineering for community systems."
)


# ==============================================================================
# Word (.docx) Formatting Helpers & Builder
# ==============================================================================
def set_run_font(run, size_pt=12, bold=False, italic=False, underline=False, color_rgb=(0, 0, 0)):
    run.font.name = FONT_NAME
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:ascii"), FONT_NAME)
    rFonts.set(qn("w:hAnsi"), FONT_NAME)
    rFonts.set(qn("w:cs"), FONT_NAME)
    rFonts.set(qn("w:eastAsia"), FONT_NAME)
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.color.rgb = RGBColor(*color_rgb)


def set_cell_shading(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def set_row_cant_split(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def append_page_field(paragraph, size_pt=11):
    r_begin = OxmlElement("w:fldChar")
    r_begin.set(qn("w:fldCharType"), "begin")
    r_instr = OxmlElement("w:instrText")
    r_instr.set(qn("xml:space"), "preserve")
    r_instr.text = " PAGE "
    r_sep = OxmlElement("w:fldChar")
    r_sep.set(qn("w:fldCharType"), "separate")
    r_end = OxmlElement("w:fldChar")
    r_end.set(qn("w:fldCharType"), "end")
    run = paragraph.add_run()
    set_run_font(run, size_pt=size_pt, bold=False)
    run._r.append(r_begin)
    run._r.append(r_instr)
    run._r.append(r_sep)
    run._r.append(r_end)


def build_docx(out_path=OUT_DOCX, blind: bool = False):
    doc = Document()

    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(2.54)
        section.right_margin = Cm(2.54)
        section.footer_distance = Cm(1.27)
        fp = section.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        append_page_field(fp, size_pt=11)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(12)
    normal.font.color.rgb = RGBColor(0, 0, 0)

    def add_p(text, bold=False, italic=False, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
              space_before=0, space_after=5, first_indent=0.0, left_indent=0.0,
              line_spacing=1.15, keep_with_next=False):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.line_spacing = line_spacing
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.keep_with_next = keep_with_next
        if left_indent:
            p.paragraph_format.left_indent = Cm(left_indent)
        if first_indent:
            p.paragraph_format.first_line_indent = Cm(first_indent)
        add_formatted_runs(p, text, size_pt=size, bold=bold, italic=italic, blind=blind)
        return p

    def add_h1(text, page_break=False):
        p = add_p(text, bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT,
                  space_before=10, space_after=4, keep_with_next=True)
        if page_break:
            p.paragraph_format.page_break_before = True
        return p

    def add_h2(text):
        return add_p(text, bold=True, size=12, align=WD_ALIGN_PARAGRAPH.LEFT,
                     space_before=8, space_after=3, keep_with_next=True)

    def add_equation(num="1"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.tab_stops.add_tab_stop(Cm(7.96), WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(15.92), WD_TAB_ALIGNMENT.RIGHT)

        def add_t(txt, bold=False, italic=False, sub=False):
            r = p.add_run(txt)
            set_run_font(r, size_pt=12, bold=bold, italic=italic)
            if sub:
                r.font.subscript = True

        add_t("\t")
        add_t("s", italic=True)
        add_t("i", italic=True, sub=True)
        add_t(" = (")
        add_t("e", bold=True)
        add_t("i", italic=True, sub=True)
        add_t(" · ")
        add_t("e", bold=True)
        add_t("i+1", italic=True, sub=True)
        add_t(") / (‖")
        add_t("e", bold=True)
        add_t("i", italic=True, sub=True)
        add_t("‖")
        add_t("2", sub=True)
        add_t(" ‖")
        add_t("e", bold=True)
        add_t("i+1", italic=True, sub=True)
        add_t("‖")
        add_t("2", sub=True)
        add_t(") ≥ ")
        add_t("τ", italic=True)
        add_t(f"\t({num})")
        return p

    def add_table(caption, headers, rows, note=None):
        # Single blank line above table per Engineering Access guidelines
        add_p("", size=10, space_before=0, space_after=4, keep_with_next=True)
        table = doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        tblPr = table._tbl.tblPr
        existing_borders = tblPr.find(qn("w:tblBorders"))
        if existing_borders is not None:
            tblPr.remove(existing_borders)
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), "8")  # 1 pt (8 eighth-points)
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), "000000")
            borders.append(b)
        tblPr.append(borders)

        set_row_header(table.rows[0])
        set_row_cant_split(table.rows[0])
        for j, h in enumerate(headers):
            cell = table.rows[0].cells[j]
            set_cell_shading(cell, "EFEFEF")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.keep_with_next = True
            add_formatted_runs(p, h, size_pt=8, bold=True, blind=blind)

        for i, row in enumerate(rows):
            set_row_cant_split(table.rows[i + 1])
            is_hl = ("This study" in row[0] or "On-site photos only" in row[0] or "INT8" in row[0])
            for j, val in enumerate(row):
                cell = table.rows[i + 1].cells[j]
                if i % 2 == 1:
                    set_cell_shading(cell, "FAFAFA")
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.line_spacing = 1.05
                # Keep every row attached to the next row / caption so tables stay intact on one page
                p.paragraph_format.keep_with_next = True
                add_formatted_runs(p, val, size_pt=8, bold=is_hl, blind=blind)

        # Caption placed immediately below table (centered) per Engineering Access guidelines
        add_p(caption, bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER,
              space_before=3, space_after=(2 if note else 8), keep_with_next=bool(note))
        if note:
            add_p(note, size=9, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=1, space_after=8)

    def add_figure(img_path, caption):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(img_path), width=Inches(6.2))
        add_p(caption, bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=2, space_after=8)

    # --- Header / Title Block (Engineering Access Guidelines) ---
    add_p(TITLE, bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)

    if not blind:
        p_auth = doc.add_paragraph()
        p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_auth.paragraph_format.space_after = Pt(3)
        # Presenting author underlined per Engineering Access guidelines
        r_a = p_auth.add_run("Chontipan Plengvittaya")
        set_run_font(r_a, size_pt=12, bold=True, underline=True)
        r_s = p_auth.add_run("1,*")
        r_s.font.superscript = True
        set_run_font(r_s, size_pt=10, bold=True)

        add_p("1School of Information and Communication Technology, University of Phayao, Phayao 56000, Thailand",
              italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
        add_p("*Corresponding author: chontipan.pl@up.ac.th, Tel: +66-83-039-9884, Fax: -",
              italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    else:
        add_p("[Double-Blind Review Copy: Author Information Removed]",
              italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)

    # --- Abstract ---
    add_h1("Abstract")
    add_p(ABSTRACT, first_indent=0.75, space_after=6)

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_kw.paragraph_format.space_after = Pt(10)
    r_k1 = p_kw.add_run("Keywords: ")
    set_run_font(r_k1, size_pt=12, bold=True)
    r_k2 = p_kw.add_run(", ".join(KEYWORDS))
    set_run_font(r_k2, size_pt=12, bold=False)

    # --- 1. Introduction (commences immediately after keywords) ---
    add_h1("1. Introduction", page_break=False)
    for para in INTRO_PARAS:
        add_p(para, first_indent=0.75)
    add_p("Three research questions guide our evaluation:",
          first_indent=0.75, space_after=3)
    for tag, body in INTRO_RQS:
        add_p(f"• {tag}: {body}", left_indent=1.0, space_after=2)

    # --- 2. Related Work and Research Hypotheses ---
    add_h1("2. Related Work and Research Hypotheses")
    for para in RELATED_PARAS:
        add_p(para, first_indent=0.75)

    add_table(
        "Table 1. Comparison of image-based waste classification studies and evaluation gaps.",
        ["Study", "Dataset (Images)", "Backbone", "Object-Disjoint Split", "Cross-Dataset Eval", "Few-Shot / Edge Ready"],
        TABLE1_ROWS,
        note="Note: MNV2 = MobileNetV2; H-YC = Hierarchical YOLO-based classifier; INT8 = 8-bit integer quantization."
    )

    add_p(RESEARCH_GAPS, first_indent=0.75, space_after=3)
    for htag, hbody in HYPOTHESES:
        add_p(f"• {htag}: {hbody}", left_indent=1.0, space_after=2)

    add_figure(FIG1_SRC, "Fig. 1. Conceptual research framework linking experimental factors, hypotheses H1–H4, and two-stage kiosk rollout.")

    # --- 3. Materials and Methods ---
    add_h1("3. Materials and Methods")
    add_h2("3.1 Datasets and Shared Five-Class Mapping")
    add_p(METHODS_3_1, first_indent=0.75)

    add_h2("3.2 Duplicate Detection and Object-Disjoint Partitioning")
    add_p(METHODS_3_2, first_indent=0.75, space_after=2)
    add_equation("1")
    add_p(METHODS_3_2_POST, first_indent=0.0)

    add_h2("3.3 Compared Models, Rationale, and Hyperparameters")
    add_p(METHODS_3_3_INTRO, first_indent=0.75)
    for item in METHODS_3_3_ITEMS:
        add_p(item, left_indent=0.6, space_after=4)
    for pnote in PROMPT_NOTES:
        add_p(f"   • {pnote}", left_indent=1.0, space_after=2)

    add_h2("3.4 Cross-Dataset Protocol, Statistical Testing, and Ethics")
    add_p(METHODS_3_4, first_indent=0.75)

    add_h2("3.5 Software Architecture and Deployment Engineering")
    for para in METHODS_3_5_PARAS:
        add_p(para, first_indent=0.75)

    add_table(
        "Table 2. Software architecture components and engineering quality attributes of the Nong Ta Wiset kiosk.",
        ["Subsystem Component", "Implementation Mechanism", "Target Quality Attribute"],
        TABLE_SE_ROWS,
    )

    add_figure(
        FIG_ARCH_SRC,
        "Fig. 2. System overview and software architecture of the offline-first browser kiosk, illustrating the Strategy inference adapter, temporal voting and hazardous safety-net layer, Stage 2 offline retraining loop, and CI/CD quality gates.",
    )

    # --- 4. Results ---
    add_h1("4. Results")
    add_h2("4.1 Object Leakage and Cross-Dataset Degradation (H1–H3)")
    for para in RESULTS_4_1:
        add_p(para, first_indent=0.75)

    add_table(
        "Table 3. Balanced accuracy (%) [95% CI] and bin-level accuracy for FP32 feature extractors across splits and unseen sites (5 shared classes on AlphaTrash/RealWaste; 4 shared non-glass classes on TrashNet).",
        ["Model", "AlphaTrash Random", "AlphaTrash Object-Disjoint (Bin)", "TrashNet Unseen (Bin)", "RealWaste Unseen (Bin)"],
        TABLE2_ROWS,
        note="Note: *Deployed application scored 96.0% on the original 849-image AlphaTrash test split; CI from 2,000 bootstrap resamples."
    )

    add_h2("4.2 Few-Shot On-Site Adaptation and Source-Data Mixing (H3–H4)")
    for para in RESULTS_4_2:
        add_p(para, first_indent=0.75)

    add_table(
        "Table 4. Few-shot balanced accuracy (%, 5-seed mean ± SD) for FP32 models using on-site photos alone vs. source mixing (4 shared non-glass classes on TrashNet; 5 on RealWaste).",
        ["Training Strategy", "TrashNet $k = 10$", "TrashNet $k = 50$", "RealWaste $k = 10$", "RealWaste $k = 50$"],
        TABLE3_ROWS,
        note="Note: CLIP (On-site photos only) outperforms AlphaTrash-mixed CLIP in all four settings (McNemar $p < .001$)."
    )

    add_figure(FIG2_SRC, "Fig. 3. (a) Object leakage and cross-dataset drop (FP32 features), and (b) few-shot adaptation at $k = 10$ and $k = 50$ on-site images per class (4 shared non-glass classes on TrashNet; 5 on RealWaste).")

    add_p(RESULTS_4_2_ERROR, first_indent=0.75)
    add_figure(FIG3_SRC, "Fig. 4. Row-normalized $5\\times5$ confusion matrices for quantized INT8 CLIP: (a) zero-shot on AlphaTrash test subset ($n = 200$) and (b) 50-shot linear probe on TrashNet held-out test images (seed 42, $n = 2,277$, including glass).")

    add_h2("4.3 Quantized Edge Footprint and Browser Latency")
    for para in RESULTS_4_3:
        add_p(para, first_indent=0.75)

    add_table(
        "Table 5. Quantization tradeoff and Chromium 138 WebAssembly (1-thread) latency across desktop and $4\\times$ CPU-throttled mobile emulation.",
        ["Model / Precision", "File Size", "Desktop $1\\times$ WASM (ms)", "$4\\times$ Mobile Emu. WASM (ms)", "WASM Init ($1\\times$ / $4\\times$)", "AlphaTrash 849 Acc. (ZS / LP)"],
        TABLE4_ROWS,
    )

    # --- 5. Discussion ---
    add_h1("5. Discussion")
    for para in DISCUSSION_PARAS:
        add_p(para, first_indent=0.75)

    # --- 6. Conclusion ---
    add_h1("6. Conclusion")
    add_p(CONCLUSION_PARA, first_indent=0.75)

    add_h1("Acknowledgements")
    if blind:
        add_p("We thank the creators of AlphaTrash, TrashNet, and RealWaste for releasing open datasets. Funding agencies and municipal partners are [Anonymized for double-blind review].", first_indent=0.75)
    else:
        add_p(ACK_PARA, first_indent=0.75)

    # --- References (IEEE Numbered [1]..[22]) ---
    add_h1("References")
    for i, (_, ieee_entry, _) in enumerate(REFS, start=1):
        add_p(f"[{i}] {ieee_entry}", size=11, align=WD_ALIGN_PARAGRAPH.LEFT,
              space_after=4, left_indent=0.9, first_indent=-0.9)

    if not blind:
        add_h1("Biographies")
        add_p(BIO_PARA, first_indent=0.75)

    doc.save(str(out_path))


def build_title_page_docx():
    doc = Document()
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(2.54)
        section.right_margin = Cm(2.54)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(12)

    def add_tp(text, bold=False, italic=False, size=12, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6, first_indent=0.0):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(space_after)
        if first_indent:
            p.paragraph_format.first_line_indent = Cm(first_indent)
        add_formatted_runs(p, text, size_pt=size, bold=bold, italic=italic)
        return p

    add_tp("TITLE PAGE (FOR DOUBLE-BLIND SUBMISSION)", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    add_tp(TITLE, bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_after = Pt(4)
    r_a = p_auth.add_run("Chontipan Plengvittaya")
    set_run_font(r_a, size_pt=12, bold=True, underline=True)
    r_s = p_auth.add_run("1,*")
    r_s.font.superscript = True
    set_run_font(r_s, size_pt=10, bold=True)

    add_tp("1School of Information and Communication Technology, University of Phayao, Phayao 56000, Thailand",
           italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=3)
    add_tp("*Corresponding author: chontipan.pl@up.ac.th, Tel: +66-83-039-9884, Fax: -",
           italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    add_tp("Acknowledgements", bold=True, size=13, space_after=4)
    add_tp(ACK_PARA, space_after=10, first_indent=0.75)

    add_tp("Author Biography", bold=True, size=13, space_after=4)
    add_tp(BIO_PARA, space_after=8, first_indent=0.75)

    doc.save(str(OUT_TITLE_DOCX))


# ==============================================================================
# LaTeX (.tex + .bib + figures) Builder
# ==============================================================================
def build_latex():
    shutil.copy2(FIG1_SRC, LATEX_DIR / FIG1_SRC.name)
    shutil.copy2(FIG_ARCH_SRC, LATEX_DIR / FIG_ARCH_SRC.name)
    shutil.copy2(FIG2_SRC, LATEX_DIR / FIG2_SRC.name)
    if FIG3_SRC.exists():
        shutil.copy2(FIG3_SRC, LATEX_DIR / FIG3_SRC.name)

    bib_content = "\n\n".join(bib for _, _, bib in REFS) + "\n"
    OUT_BIB.write_text(bib_content, encoding="utf-8")

    def tex_table_rows(rows):
        lines = []
        for row in rows:
            cells = [render_latex_text(c) for c in row]
            is_hl = ("This study" in row[0] or "On-site photos only" in row[0] or "INT8" in row[0])
            if is_hl:
                cells = [rf"\textbf{{{c}}}" for c in cells]
            lines.append(" & ".join(cells) + r" \\")
        return "\n".join(lines)

    intro_tex = "\n\n".join(render_latex_text(p) for p in INTRO_PARAS)
    rqs_tex = "\n".join(
        rf"  \item \textbf{{{render_latex_text(tag)}}}: {render_latex_text(body)}"
        for tag, body in INTRO_RQS
    )
    rel_tex = "\n\n".join(render_latex_text(p) for p in RELATED_PARAS)
    hyp_tex = "\n".join(
        rf"  \item \textbf{{{htag}}}: {render_latex_text(hb)}"
        for htag, hb in HYPOTHESES
    )
    m33_items_tex = "\n\n".join(render_latex_text(p) for p in METHODS_3_3_ITEMS)
    prompt_tex = "\n".join(
        rf"  \item {render_latex_text(p)}" for p in PROMPT_NOTES
    )
    m35_tex = "\n\n".join(render_latex_text(p) for p in METHODS_3_5_PARAS)
    r41_tex = "\n\n".join(render_latex_text(p) for p in RESULTS_4_1)
    r42_tex = "\n\n".join(render_latex_text(p) for p in RESULTS_4_2)
    r43_tex = "\n\n".join(render_latex_text(p) for p in RESULTS_4_3)
    disc_tex = "\n\n".join(render_latex_text(p) for p in DISCUSSION_PARAS)

    tex = rf"""% Ready-to-compile IEEEtran draft structured for Engineering Access (Mahasarakham University).
% When submitting on ThaiJO (https://ph02.tci-thaijo.org/index.php/mijet), copy this body into the official Engineering Access LaTeX template class if required.
\documentclass[journal]{{IEEEtran}}

\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
\usepackage{{cite}}
\usepackage{{amsmath,amssymb}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}
\usepackage{{array}}
\usepackage{{url}}
\usepackage[normalem]{{ulem}}
\usepackage{{hyperref}}

\title{{{render_latex_text(TITLE)}}}

\author{{%
  \uline{{Chontipan Plengvittaya}}$^{{1,*}}$%
  \thanks{{$^{{1}}$School of Information and Communication Technology, University of Phayao, Phayao 56000, Thailand.}}%
  \thanks{{$^{{*}}$Corresponding author: \texttt{{chontipan.pl@up.ac.th}}, Tel: \texttt{{+66-83-039-9884}}, Fax: -.}}%
}}

\begin{{document}}
\maketitle

\begin{{abstract}}
{render_latex_text(ABSTRACT)}
\end{{abstract}}

\begin{{IEEEkeywords}}
{", ".join(KEYWORDS)}
\end{{IEEEkeywords}}

\section{{Introduction}}
{intro_tex}

Three research questions guide our evaluation:
\begin{{itemize}}
{rqs_tex}
\end{{itemize}}

\section{{Related Work and Research Hypotheses}}
{rel_tex}

\begin{{table*}}[t]
\centering
\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{llllll}}
\toprule
\textbf{{Study}} & \textbf{{Dataset (Images)}} & \textbf{{Backbone}} & \textbf{{Object-Disjoint Split}} & \textbf{{Cross-Dataset Eval}} & \textbf{{Few-Shot / Edge Ready}} \\
\midrule
{tex_table_rows(TABLE1_ROWS)}
\bottomrule
\end{{tabular}}%
}}
\caption{{Comparison of image-based waste classification studies and evaluation gaps.}}
\label{{tab:studies}}
\begin{{flushleft}}\footnotesize Note: MNV2 = MobileNetV2; H-YC = Hierarchical YOLO-based classifier; INT8 = 8-bit integer quantization.\end{{flushleft}}
\end{{table*}}

{render_latex_text(RESEARCH_GAPS)}
\begin{{itemize}}
{hyp_tex}
\end{{itemize}}

\begin{{figure*}}[t]
\centering
\includegraphics[width=0.92\textwidth]{{fig1_framework_en.jpg}}
\caption{{Conceptual research framework linking experimental factors, hypotheses H1--H4, and two-stage kiosk rollout.}}
\label{{fig:framework}}
\end{{figure*}}

\section{{Materials and Methods}}
\subsection{{Datasets and Shared Five-Class Mapping}}
{render_latex_text(METHODS_3_1)}

\subsection{{Duplicate Detection and Object-Disjoint Partitioning}}
{render_latex_text(METHODS_3_2)}
\begin{{equation}}\label{{eq:cosine_group}}
s_i = \frac{{\mathbf{{e}}_i \cdot \mathbf{{e}}_{{i+1}}}}{{\|\mathbf{{e}}_i\|_2 \|\mathbf{{e}}_{{i+1}}\|_2}} \ge \tau, \quad \tau = 0.85
\end{{equation}}
{render_latex_text(METHODS_3_2_POST)}

\subsection{{Compared Models, Rationale, and Hyperparameters}}
{render_latex_text(METHODS_3_3_INTRO)}

{m33_items_tex}
\begin{{itemize}}
{prompt_tex}
\end{{itemize}}

\subsection{{Cross-Dataset Protocol, Statistical Testing, and Ethics}}
{render_latex_text(METHODS_3_4)}

\subsection{{Software Architecture and Deployment Engineering}}
{m35_tex}

\begin{{table*}}[t]
\centering
\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{lll}}
\toprule
\textbf{{Subsystem Component}} & \textbf{{Implementation Mechanism}} & \textbf{{Target Quality Attribute}} \\
\midrule
{tex_table_rows(TABLE_SE_ROWS)}
\bottomrule
\end{{tabular}}%
}}
\caption{{Software architecture components and engineering quality attributes of the Nong Ta Wiset kiosk.}}
\label{{tab:se_arch}}
\end{{table*}}

\begin{{figure*}}[t]
\centering
\includegraphics[width=0.94\textwidth]{{fig_architecture_en.jpg}}
\caption{{System overview and software architecture of the offline-first browser kiosk, illustrating the Strategy inference adapter, temporal voting and hazardous safety-net layer, Stage 2 offline retraining loop, and CI/CD quality gates.}}
\label{{fig:architecture}}
\end{{figure*}}

\section{{Results}}
\subsection{{Object Leakage and Cross-Dataset Degradation (H1--H3)}}
{r41_tex}

\begin{{table*}}[t]
\centering
\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{lllll}}
\toprule
\textbf{{Model}} & \textbf{{AlphaTrash Random}} & \textbf{{AlphaTrash Object-Disjoint (Bin)}} & \textbf{{TrashNet Unseen (Bin)}} & \textbf{{RealWaste Unseen (Bin)}} \\
\midrule
{tex_table_rows(TABLE2_ROWS)}
\bottomrule
\end{{tabular}}%
}}
\caption{{Balanced accuracy (\%) [95\% CI] and bin-level accuracy for FP32 feature extractors across splits and unseen sites (5 shared classes on AlphaTrash/RealWaste; 4 shared non-glass classes on TrashNet).}}
\label{{tab:cross_domain}}
\begin{{flushleft}}\footnotesize Note: *Deployed application scored 96.0\% on the original 849-image AlphaTrash test split; CI from 2,000 bootstrap resamples.\end{{flushleft}}
\end{{table*}}

\subsection{{Few-Shot On-Site Adaptation and Source-Data Mixing (H3--H4)}}
{r42_tex}

\begin{{table*}}[t]
\centering
\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{lllll}}
\toprule
\textbf{{Training Strategy}} & \textbf{{TrashNet $k=10$}} & \textbf{{TrashNet $k=50$}} & \textbf{{RealWaste $k=10$}} & \textbf{{RealWaste $k=50$}} \\
\midrule
{tex_table_rows(TABLE3_ROWS)}
\bottomrule
\end{{tabular}}%
}}
\caption{{Few-shot balanced accuracy (\%, 5-seed mean $\pm$ SD) for FP32 models using on-site photos alone vs.\ source mixing (4 shared non-glass classes on TrashNet; 5 on RealWaste).}}
\label{{tab:few_shot}}
\begin{{flushleft}}\footnotesize Note: CLIP (On-site photos only) outperforms AlphaTrash-mixed CLIP in all four settings (McNemar $p < .001$).\end{{flushleft}}
\end{{table*}}

\begin{{figure*}}[t]
\centering
\includegraphics[width=0.94\textwidth]{{fig2_results_en.jpg}}
\caption{{(a) Object leakage and cross-dataset drop (FP32 features), and (b) few-shot adaptation at $k = 10$ and $k = 50$ on-site images per class (4 shared non-glass classes on TrashNet; 5 on RealWaste).}}
\label{{fig:results}}
\end{{figure*}}

{render_latex_text(RESULTS_4_2_ERROR)}

\begin{{figure*}}[t]
\centering
\includegraphics[width=0.95\textwidth]{{fig3_confusion_en.jpg}}
\caption{{Row-normalized $5\times5$ confusion matrices for quantized INT8 CLIP: (a) zero-shot on AlphaTrash test subset ($n = 200$) and (b) 50-shot linear probe on TrashNet held-out test images (seed 42, $n = 2,277$, including glass).}}
\label{{fig:confusion}}
\end{{figure*}}

\subsection{{Quantized Edge Footprint and Browser Latency}}\label{{sec:quant}}
{r43_tex}

\begin{{table*}}[t]
\centering
\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{llllll}}
\toprule
\textbf{{Model / Precision}} & \textbf{{File Size}} & \textbf{{Desktop $1\times$ WASM (ms)}} & \textbf{{$4\times$ Mobile Emu.\ WASM (ms)}} & \textbf{{WASM Init ($1\times$ / $4\times$)}} & \textbf{{AlphaTrash 849 Acc.\ (ZS / LP)}} \\
\midrule
{tex_table_rows(TABLE4_ROWS)}
\bottomrule
\end{{tabular}}%
}}
\caption{{Quantization tradeoff and Chromium 138 WebAssembly (1-thread) latency across desktop and $4\times$ CPU-throttled mobile emulation.}}
\label{{tab:quant}}
\end{{table*}}

\section{{Discussion}}
{disc_tex}

\section{{Conclusion}}
{render_latex_text(CONCLUSION_PARA)}

\section*{{Acknowledgements}}
{render_latex_text(ACK_PARA)}

\bibliographystyle{{IEEEtran}}
\bibliography{{references}}

\section*{{Biographies}}
{render_latex_text(BIO_PARA)}

\end{{document}}
"""
    OUT_TEX.write_text(tex, encoding="utf-8")


if __name__ == "__main__":
    build_docx(OUT_DOCX, blind=False)
    build_docx(OUT_BLIND_DOCX, blind=True)
    build_title_page_docx()
    build_latex()
    plain_abs = re.sub(r"[\$\\]", " ", ABSTRACT)
    # Count words matching original whitespace tokens stripped of formatting markers
    abs_words = len(ABSTRACT.replace("$", "").replace("\\ge", ">=").split())
    print(f"OUT_DOCX:       {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.1f} KB)")
    print(f"OUT_BLIND_DOCX: {OUT_BLIND_DOCX} ({OUT_BLIND_DOCX.stat().st_size / 1024:.1f} KB)")
    print(f"OUT_TITLE_DOCX: {OUT_TITLE_DOCX} ({OUT_TITLE_DOCX.stat().st_size / 1024:.1f} KB)")
    print(f"OUT_TEX:        {OUT_TEX} ({OUT_TEX.stat().st_size / 1024:.1f} KB)")
    print(f"OUT_BIB:        {OUT_BIB} ({OUT_BIB.stat().st_size / 1024:.1f} KB)")
    print(f"ABSTRACT_WORDS: {abs_words} | KEYWORDS: {len(KEYWORDS)} | REFS: {len(REFS)}")
