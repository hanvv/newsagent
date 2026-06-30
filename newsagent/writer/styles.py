STYLES = {
    "深度分析": {
        "description": "3000字左右，数据驱动，逻辑严密，适合深度阅读",
        "word_count": 3000,
        "instructions": "请以深度分析的方式撰写，引用相关数据和案例，结构完整（引言→背景→分析→结论），语气专业客观。",
    },
    "轻松解读": {
        "description": "1500字左右，通俗易懂，适合公众号阅读",
        "word_count": 1500,
        "instructions": "请以轻松易懂的语言撰写，类比生活化，段落短小精悍，适当使用emoji，让普通读者也能理解。",
    },
    "快讯短评": {
        "description": "500字左右，快速点评，直击重点",
        "word_count": 500,
        "instructions": "请以精炼的短评方式撰写，开篇点题，快速给出观点和判断，不做冗长论述。",
    },
    "自定义": {
        "description": "用户自定义风格",
        "word_count": 0,
        "instructions": "",
    },
}


def get_style_info(style_name: str) -> dict:
    return STYLES.get(style_name, STYLES["轻松解读"])
