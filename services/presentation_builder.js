const pptxgen = require("pptxgenjs");
const fs = require("fs");

// Read config from stdin
let raw = "";
process.stdin.on("data", d => raw += d);
process.stdin.on("end", async () => {
  try {
    const config = JSON.parse(raw);
    await buildPresentation(config);
    console.log("OK:" + config.outputPath);
  } catch (e) {
    console.error("ERR:" + e.message);
    process.exit(1);
  }
});

// ─── Style Definitions ────────────────────────────────────────────────────────

const STYLES = {
  minimalist: {
    bg:        "FFFFFF",
    titleBg:   "FFFFFF",
    accent:    "212121",
    text:      "212121",
    subtext:   "757575",
    cardBg:    "F5F5F5",
    titleFont: "Calibri",
    bodyFont:  "Calibri",
    titleSize: 40,
    bodySize:  15,
  },
  corporate: {
    bg:        "F4F6FB",
    titleBg:   "1E2761",
    accent:    "1E2761",
    text:      "1E2761",
    subtext:   "455A8A",
    cardBg:    "CADCFC",
    titleFont: "Calibri",
    bodyFont:  "Calibri",
    titleSize: 40,
    bodySize:  15,
  },
  dark: {
    bg:        "1A1A2E",
    titleBg:   "16213E",
    accent:    "E94560",
    text:      "EAEAEA",
    subtext:   "A0A0B0",
    cardBg:    "16213E",
    titleFont: "Arial Black",
    bodyFont:  "Arial",
    titleSize: 40,
    bodySize:  15,
  },
  nature: {
    bg:        "F0F7F0",
    titleBg:   "2C5F2D",
    accent:    "2C5F2D",
    text:      "2C5F2D",
    subtext:   "4A7B4B",
    cardBg:    "DCF0DC",
    titleFont: "Georgia",
    bodyFont:  "Calibri",
    titleSize: 40,
    bodySize:  15,
  },
  bold: {
    bg:        "FFF8F0",
    titleBg:   "F96167",
    accent:    "F96167",
    text:      "2F3C7E",
    subtext:   "555E99",
    cardBg:    "FFE8E8",
    titleFont: "Impact",
    bodyFont:  "Arial",
    titleSize: 42,
    bodySize:  15,
  },
  ocean: {
    bg:        "EAF4FB",
    titleBg:   "065A82",
    accent:    "065A82",
    text:      "065A82",
    subtext:   "1C7293",
    cardBg:    "C8E6F5",
    titleFont: "Trebuchet MS",
    bodyFont:  "Calibri",
    titleSize: 40,
    bodySize:  15,
  },
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function hexToRgb(hex) {
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  return { r, g, b };
}

function isDark(hex) {
  const { r, g, b } = hexToRgb(hex);
  return (0.299 * r + 0.587 * g + 0.114 * b) < 128;
}

function textOnBg(bgHex) {
  return isDark(bgHex) ? "FFFFFF" : "1A1A1A";
}

// ─── Slide Builders ───────────────────────────────────────────────────────────

function addTitleSlide(pres, slide, s, config) {
  // Full background
  slide.background = { color: s.titleBg };

  const textColor = textOnBg(s.titleBg);

  // Subtle accent shape
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 4.8, w: 10, h: 0.825,
    fill: { color: s.accent, transparency: isDark(s.titleBg) ? 60 : 80 },
    line: { color: s.accent, transparency: 100 },
  });

  // Title
  slide.addText(config.title, {
    x: 0.6, y: 1.5, w: 8.8, h: 1.4,
    fontSize: s.titleSize + 4,
    fontFace: s.titleFont,
    bold: true,
    color: textColor,
    align: "center",
    valign: "middle",
  });

  // Subtitle
  if (config.subtitle) {
    slide.addText(config.subtitle, {
      x: 0.6, y: 3.1, w: 8.8, h: 0.8,
      fontSize: s.bodySize + 2,
      fontFace: s.bodyFont,
      color: textColor,
      align: "center",
      valign: "middle",
      italic: true,
    });
  }

  // Slide count badge
  slide.addText(`${config.slides.length} slides`, {
    x: 0, y: 4.85, w: 10, h: 0.5,
    fontSize: 11,
    fontFace: s.bodyFont,
    color: textOnBg(s.accent),
    align: "center",
    valign: "middle",
  });
}

function addContentSlide(pres, slide, s, slideData, idx, total) {
  slide.background = { color: s.bg };
  const isDarkBg = isDark(s.bg);

  // Slide number — top right
  slide.addText(`${idx} / ${total}`, {
    x: 8.5, y: 0.12, w: 1.3, h: 0.28,
    fontSize: 9,
    fontFace: s.bodyFont,
    color: s.subtext,
    align: "right",
  });

  // Title bar — left accent line + title text
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.5, y: 0.38, w: 0.06, h: 0.65,
    fill: { color: s.accent },
    line: { color: s.accent, transparency: 100 },
  });

  slide.addText(slideData.title, {
    x: 0.68, y: 0.35, w: 8.5, h: 0.72,
    fontSize: 22,
    fontFace: s.titleFont,
    bold: true,
    color: s.text,
    valign: "middle",
    margin: 0,
  });

  const points = slideData.points || [];

  if (points.length === 0) return;

  // Decide layout: ≤4 points → cards grid, >4 → bullet list
  if (points.length <= 4) {
    // Card grid layout
    const cols = points.length <= 2 ? points.length : 2;
    const rows = Math.ceil(points.length / cols);
    const cardW = cols === 1 ? 8.8 : 4.1;
    const cardH = rows === 1 ? 3.5 : 1.65;
    const startX = cols === 1 ? 0.6 : 0.5;
    const startY = 1.25;
    const gapX = 0.3;
    const gapY = 0.25;

    points.forEach((pt, i) => {
      const col = i % cols;
      const row = Math.floor(i / cols);
      const x = startX + col * (cardW + gapX);
      const y = startY + row * (cardH + gapY);

      // Card background
      slide.addShape(pres.shapes.RECTANGLE, {
        x, y, w: cardW, h: cardH,
        fill: { color: s.cardBg },
        line: { color: s.accent, transparency: 75 },
        shadow: { type: "outer", color: "000000", blur: 5, offset: 2, angle: 135, opacity: 0.08 },
      });

      // Accent top strip
      slide.addShape(pres.shapes.RECTANGLE, {
        x, y, w: cardW, h: 0.06,
        fill: { color: s.accent },
        line: { color: s.accent, transparency: 100 },
      });

      // Card text
      const lines = pt.split(":");
      const hasLabel = lines.length > 1;
      if (hasLabel) {
        slide.addText([
          { text: lines[0].trim(), options: { bold: true, breakLine: true, fontSize: s.bodySize + 1, color: s.text } },
          { text: lines.slice(1).join(":").trim(), options: { fontSize: s.bodySize - 1, color: s.subtext } },
        ], {
          x: x + 0.18, y: y + 0.18, w: cardW - 0.36, h: cardH - 0.28,
          fontFace: s.bodyFont,
          valign: "top",
          wrap: true,
        });
      } else {
        slide.addText(pt, {
          x: x + 0.18, y: y + 0.18, w: cardW - 0.36, h: cardH - 0.28,
          fontSize: s.bodySize,
          fontFace: s.bodyFont,
          color: s.text,
          valign: "top",
          wrap: true,
        });
      }
    });

  } else {
    // Bullet list layout
    const items = points.map((pt, i) => ({
      text: pt,
      options: {
        bullet: true,
        breakLine: i < points.length - 1,
        fontSize: s.bodySize,
        color: s.text,
        paraSpaceAfter: 6,
      },
    }));

    slide.addText(items, {
      x: 0.6, y: 1.2, w: 8.8, h: 4.0,
      fontFace: s.bodyFont,
      valign: "top",
      wrap: true,
    });
  }
}

function addEndSlide(pres, slide, s, config) {
  slide.background = { color: s.titleBg };
  const textColor = textOnBg(s.titleBg);

  slide.addShape(pres.shapes.OVAL, {
    x: 3.5, y: 0.8, w: 3, h: 3,
    fill: { color: s.accent, transparency: isDark(s.titleBg) ? 70 : 85 },
    line: { color: s.accent, transparency: 100 },
  });

  slide.addText(config.endMessage || "Thank You!", {
    x: 0.5, y: 1.5, w: 9, h: 1.5,
    fontSize: s.titleSize,
    fontFace: s.titleFont,
    bold: true,
    color: textColor,
    align: "center",
    valign: "middle",
  });

  if (config.endSubtext) {
    slide.addText(config.endSubtext, {
      x: 0.5, y: 3.3, w: 9, h: 0.8,
      fontSize: s.bodySize,
      fontFace: s.bodyFont,
      color: textColor,
      align: "center",
      italic: true,
    });
  }
}

// ─── Main Builder ─────────────────────────────────────────────────────────────

async function buildPresentation(config) {
  const s = STYLES[config.style] || STYLES.minimalist;
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.title  = config.title;

  // Title slide
  const titleSlide = pres.addSlide();
  addTitleSlide(pres, titleSlide, s, config);

  // Content slides
  config.slides.forEach((slideData, i) => {
    const slide = pres.addSlide();
    addContentSlide(pres, slide, s, slideData, i + 1, config.slides.length);
  });

  // End slide
  const endSlide = pres.addSlide();
  addEndSlide(pres, endSlide, s, config);

  await pres.writeFile({ fileName: config.outputPath });
}
