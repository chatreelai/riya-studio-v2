from PIL import Image, ImageDraw, ImageFont
import os

WIDTH = 720

FONT_SIZE = 28
LINE_HEIGHT = 36
MAX_WIDTH = 420

PADDING_X = 18
PADDING_Y = 12

START_Y = 420
SIDE_MARGIN = 60


def get_font(size):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except:
        return ImageFont.load_default()


def wrap(draw, text, font):
    words = text.split()
    lines = []
    current = ""

    for w in words:
        test = current + (" " if current else "") + w
        if draw.textbbox((0,0), test, font=font)[2] <= MAX_WIDTH:
            current = test
        else:
            lines.append(current)
            current = w

    if current:
        lines.append(current)

    return lines


def parse(script):
    msgs = []
    me = None
    other = None

    for l in script.split("\n"):
        if l.startswith("ME:"):
            me = l.replace("ME:", "").strip()
        elif l.startswith("OTHER:"):
            other = l.replace("OTHER:", "").strip()

    for l in script.split("\n"):
        if ":" not in l:
            continue

        s, t = l.split(":",1)
        s, t = s.strip(), t.strip()

        if s == me:
            msgs.append(("me", t))
        elif s == other:
            msgs.append(("other", t))

    return msgs


def generate_chat_images(script, theme):

    os.makedirs("output/frames", exist_ok=True)

    font = get_font(FONT_SIZE)
    msgs = parse(script)

    page_msgs = []
    long_count = 0
    frame_id = 1

    for msg in msgs:

        dummy = ImageDraw.Draw(Image.new("RGB",(WIDTH,2000)))
        lines = wrap(dummy, msg[1], font)

        if len(lines) >= 3:
            long_count += 1

        page_msgs.append(msg)

        max_msgs = 5 if long_count >= 3 else 7

        # 🔥 PAGE RESET (NO OVERLAP)
        if len(page_msgs) > max_msgs:
            page_msgs = [msg]
            long_count = 0

        # 🔥 TRANSPARENT BACKGROUND (THIS IS THE KEY FIX)
        img = Image.new("RGBA",(WIDTH,1280),(0,0,0,0))
        draw = ImageDraw.Draw(img)

        y = START_Y

        for sender, text in page_msgs:

            lines = wrap(draw, text, font)

            text_h = len(lines) * LINE_HEIGHT
            bubble_h = text_h + (PADDING_Y * 2)

            text_widths = [draw.textbbox((0,0), l, font=font)[2] for l in lines]
            bubble_w = max(text_widths) + (PADDING_X * 2)

            bubble_w = min(bubble_w, MAX_WIDTH + (PADDING_X * 2))

            if sender == "me":
                x = WIDTH - bubble_w - SIDE_MARGIN
                color = (0,122,255,255)   # ✅ FULL SOLID
            else:
                x = SIDE_MARGIN
                color = (44,44,46,255)   # ✅ FULL SOLID

            # ✅ NORMAL BUBBLE (NO TRANSPARENCY)
            draw.rounded_rectangle(
                [x, y, x + bubble_w, y + bubble_h],
                radius=20,
                fill=color
            )

            ty = y + PADDING_Y

            for line in lines:
                draw.text((x + PADDING_X, ty), line, fill=(255,255,255,255), font=font)
                ty += LINE_HEIGHT

            y += bubble_h + 18

        img.save(f"output/frames/frame_{frame_id:03d}.png")
        frame_id += 1

    print("✅ Perfect floating bubbles ready")
