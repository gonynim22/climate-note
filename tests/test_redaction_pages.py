"""개인정보 가림: 쪽 그림·가림 칠하기·내보내기. 합성 사진·PDF만 쓴다."""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QMarginsF, QSizeF, Qt
from PySide6.QtGui import (QColor, QFont, QImage, QImageIOHandler, QImageReader, QImageWriter, QPageLayout, QPageSize,
                           QPainter, QPdfWriter, QTransform)

import file_conversion as fc
from redaction import pages
from redaction.marks import Mark


@pytest.fixture(autouse=True)
def gui(qapp):
    yield


def picture(path, width=400, height=300, alpha=False):
    image = QImage(width, height, QImage.Format_ARGB32 if alpha else QImage.Format_RGB32)
    image.fill(Qt.transparent if alpha else Qt.white)
    painter = QPainter(image)
    painter.fillRect(100, 100, 100, 50, QColor("#D92D20"))
    painter.end()
    image.setText("private", "location metadata")
    assert image.save(str(path), quality=95)
    return path


def pdf(path, page_count=2, size=QPageSize(QPageSize.A4)):
    writer = QPdfWriter(str(path))
    writer.setPageSize(size)
    writer.setResolution(72)
    painter = QPainter(writer)
    painter.setFont(QFont("Malgun Gothic", 20))
    for index in range(page_count):
        if index:
            assert writer.newPage()
        painter.fillRect(60, 60, 200, 40, Qt.red)
        painter.drawText(60, 200, f"홍길동 010-1234-5678 ({index + 1}쪽)")
    painter.end()
    del writer
    return path


def mark(rect, page=0, masked=True, style="black", kind="PHONE"):
    return Mark(id=1, page=page, rect=rect, kind=kind, sure=True, masked=masked, style=style)


def export(tmp_path, source, marks_by_page):
    stage = tmp_path / "stage"
    stage.mkdir(exist_ok=True)
    seen = []
    return pages.export(source, marks_by_page, stage, seen.append), seen


def rgb(color):
    return color.red(), color.green(), color.blue()


@pytest.mark.parametrize("extension", ["jpg", "png", "webp", "bmp"])
def test_image_round_trip_keeps_format_and_blacks_out_mark(tmp_path, extension):
    path = picture(tmp_path / f"photo.{extension}")
    before = path.read_bytes()
    source = pages.open_source(path)
    assert (source.kind, source.extension, source.pages) == ("image", extension, 1)
    output, seen = export(tmp_path, source, {0: [mark((0.25, 1 / 3, 0.5, 0.5))]})
    assert output.name == f"photo_가림.{extension}" and seen == [0]
    reader = QImageReader(str(output))
    assert bytes(reader.format()).decode() == ("jpeg" if extension == "jpg" else extension)
    result = reader.read()
    assert (result.width(), result.height()) == (400, 300)
    assert rgb(result.pixelColor(150, 125)) == (0, 0, 0)                         # 가린 자리
    assert all(abs(c - 255) <= 8 for c in rgb(result.pixelColor(300, 250)))      # 가리지 않은 흰 바탕
    assert not result.textKeys()                                                 # 숨은 정보 없음
    assert path.read_bytes() == before                                           # 원본 그대로


def test_jpeg_exif_orientation_is_applied_and_dropped(tmp_path):                 # Review Focus 1
    upright = QImage(300, 400, QImage.Format_RGB32)
    upright.fill(Qt.white)
    painter = QPainter(upright)
    painter.fillRect(0, 0, 300, 40, Qt.blue)                                     # 바로 선 그림의 위쪽 띠
    painter.end()
    path = tmp_path / "phone.jpg"
    writer = QImageWriter(str(path), b"jpg")
    writer.setTransformation(QImageIOHandler.TransformationRotate90)            # 옆으로 누운 채 저장 + EXIF 방향
    assert writer.write(upright.transformed(QTransform().rotate(-90)))
    source = pages.open_source(path)
    shown = pages.render(source, 0)
    assert (shown.width(), shown.height()) == (300, 400) and shown.pixelColor(150, 20).blue() > 200
    output, _ = export(tmp_path, source, {0: [mark((0.0, 0.5, 1.0, 0.6))]})
    raw = QImageReader(str(output))
    raw.setAutoTransform(False)
    assert raw.transformation() == QImageIOHandler.TransformationNone
    result = raw.read()
    assert (result.width(), result.height()) == (300, 400)
    assert result.pixelColor(150, 20).blue() > 200 and rgb(result.pixelColor(150, 220)) == (0, 0, 0)


def test_png_alpha_survives_outside_mark(tmp_path):                              # Review Focus 2
    source = pages.open_source(picture(tmp_path / "logo.png", alpha=True))
    output, _ = export(tmp_path, source, {0: [mark((0.5, 0.5, 0.75, 0.75))]})
    result = QImage(str(output))
    assert result.pixelColor(250, 200).alpha() == 255 and rgb(result.pixelColor(250, 200)) == (0, 0, 0)
    assert result.pixelColor(20, 20).alpha() == 0
    assert result.pixelColor(150, 125).alpha() == 255 and result.pixelColor(150, 125).red() > 200


def test_pdf_round_trip_keeps_page_count_and_size(tmp_path):
    path = pdf(tmp_path / "doc.pdf")
    source = pages.open_source(path)
    assert (source.kind, source.extension, source.pages) == ("pdf", "pdf", 2)
    first = pages.render(source, 0)
    assert abs(first.width() - round(595 * pages.SOURCE_DPI / 72)) <= 3 and not first.hasAlphaChannel()
    output, seen = export(tmp_path, source, {0: [mark((0.05, 0.05, 0.5, 0.15))]})
    assert output.name == "doc_가림.pdf" and seen == [0, 1]
    again = pages.open_source(output)
    assert again.pages == 2
    reader, _ = fc.pdf_reader(output)
    assert abs(reader.size().width() - 595) <= 1 and abs(reader.size().height() - 842) <= 1
    masked_page, plain_page = pages.render(again, 0), pages.render(again, 1)
    x, y = int(masked_page.width() * 0.2), int(masked_page.height() * 0.1)
    assert rgb(masked_page.pixelColor(x, y)) == (0, 0, 0)                        # 1쪽의 빨간 네모 자리가 검다
    assert plain_page.pixelColor(x, y).red() > 200 and plain_page.pixelColor(x, y).green() < 80   # 2쪽은 그대로 빨갛다
    original = pages.to_rgb(pages.render(source, 1)).astype(np.int16)
    assert np.abs(pages.to_rgb(plain_page).astype(np.int16) - original).mean() < 3


def test_landscape_pdf_page_keeps_its_shape(tmp_path):
    path = pdf(tmp_path / "wide.pdf", 1, QPageSize(QSizeF(800, 300), QPageSize.Point, "", QPageSize.ExactMatch))
    output, _ = export(tmp_path, pages.open_source(path), {0: [mark((0.1, 0.1, 0.2, 0.2))]})
    reader, _ = fc.pdf_reader(output)
    assert abs(reader.size().width() - 800) <= 1 and abs(reader.size().height() - 300) <= 1


def test_mosaic_block_is_flat_and_coarse(tmp_path):
    image = QImage(400, 300, QImage.Format_RGB32)
    for y in range(300):
        for x in range(400):
            image.setPixelColor(x, y, QColor((x * 7) % 256, (y * 5) % 256, (x + y) % 256))
    face = mark((0.25, 0.2, 0.55, 0.6), style="mosaic", kind="FACE")             # 120×120 화소
    painted = pages.paint(image, [face])
    block = painted.copy(100, 60, 20, 20)                                        # 칸 = 짧은 변 / 6 = 20
    assert len({block.pixel(x, y) for x in range(20) for y in range(20)}) == 1
    assert painted.pixel(110, 70) != painted.pixel(130, 70)                      # 옆 칸은 다른 색
    assert painted.pixel(50, 50) == image.pixel(50, 50)                          # 밖은 그대로
    assert image.pixel(110, 70) == QColor((110 * 7) % 256, (70 * 5) % 256, 180).rgb()   # 원본은 바뀌지 않는다


def test_unmasked_marks_change_nothing(tmp_path):
    image = QImage(str(picture(tmp_path / "a.png")))
    painted = pages.paint(image, [mark((0.25, 0.33, 0.5, 0.5), masked=False)])
    assert painted == image


def test_open_source_rejects_wrong_kinds(tmp_path):
    text = tmp_path / "memo.txt"
    text.write_text("x", encoding="utf-8")
    fake = tmp_path / "fake.png"
    fake.write_bytes(b"not a picture")
    with pytest.raises(pages.RedactionError, match="지원하지 않는 형식"):
        pages.open_source(text)
    with pytest.raises(pages.RedactionError, match="사진을 읽을 수 없어요"):
        pages.open_source(fake)
    with pytest.raises(pages.RedactionError, match="지원하지 않는 형식"):
        pages.open_source(tmp_path)
    with pytest.raises(pages.RedactionError, match="100쪽까지"):
        pages.open_source(pdf(tmp_path / "long.pdf", pages.MAX_PAGES + 1))
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.4 nothing")
    with pytest.raises(pages.RedactionError, match="열 수 없는 PDF"):
        pages.open_source(broken)


def test_unchanged_detects_edit(tmp_path):
    source = pages.open_source(picture(tmp_path / "a.png"))
    assert pages.unchanged(source)
    picture(source.path, 401, 300)
    assert not pages.unchanged(source)


def test_export_refuses_changed_source(tmp_path):
    source = pages.open_source(picture(tmp_path / "a.png"))
    picture(source.path, 401, 300)
    with pytest.raises(pages.RedactionError, match="파일이 바뀌었어요"):
        export(tmp_path, source, {0: [mark((0.1, 0.1, 0.2, 0.2))]})


def test_output_name_appends_suffix(tmp_path):
    path = pdf(tmp_path / "민원 회신.PDF", 1)
    assert pages.output_name(pages.open_source(path)) == "민원 회신_가림.pdf"


def test_publish_adds_number_when_name_taken(tmp_path):                          # Review Focus 3
    source = pages.open_source(picture(tmp_path / "a.png"))
    taken = tmp_path / "a_가림.png"
    taken.write_bytes(b"earlier result")
    output, _ = export(tmp_path, source, {0: [mark((0.1, 0.1, 0.2, 0.2))]})
    final = fc.publish_output(output, tmp_path, pages.output_name(source))
    assert final.name == "a_가림 (1).png" and taken.read_bytes() == b"earlier result"


def test_hidden_pdf_layers_are_reported(tmp_path):
    plain = pages.open_source(pdf(tmp_path / "plain.pdf", 1))
    assert plain.hidden == ()
    form = tmp_path / "form.pdf"
    form.write_bytes(pdf(tmp_path / "base.pdf", 1).read_bytes() + b"\n% << /Subtype /Widget /FT /Tx /V (HONG) >>\n")
    assert pages.open_source(form).hidden == ("입력란",)
    noted = tmp_path / "noted.pdf"
    noted.write_bytes(pdf(tmp_path / "base2.pdf", 1).read_bytes() + b"\n% << /Type /Annot /Subtype /Square >> << /Subtype/Link >>\n")
    assert pages.open_source(noted).hidden == ("주석",)


def test_to_rgb_puts_transparency_on_white(tmp_path):
    image = QImage(str(picture(tmp_path / "logo.png", alpha=True)))
    array = pages.to_rgb(image)
    assert array.shape == (300, 400, 3) and array.dtype == np.uint8
    assert tuple(array[20, 20]) == (255, 255, 255) and array[125, 150, 0] > 200 and array[125, 150, 1] < 80


def test_to_rgb_owns_its_pixels():
    """배열이 QImage의 버퍼를 빌려 쓰면 그림이 지워진 뒤 읽다가 프로세스가 죽는다(줄 채움이 없는 폭에서, 2026-11-28 worker 충돌)."""
    image = QImage(400, 300, QImage.Format_RGB32)        # 400×3 = 1200바이트: 줄 끝 채움이 없다
    image.fill(QColor(10, 20, 30))
    array = pages.to_rgb(image)
    assert array.flags.owndata and array.base is None
    del image
    assert tuple(array[299, 399]) == (10, 20, 30)


def test_black_box_wins_over_overlapping_mosaic():
    """검은 가림 위에 원본으로 만든 모자이크가 덮이면 가린 번호의 색이 다시 섞여 나온다(최종 검토). 검정이 늘 위다."""
    image = QImage(400, 300, QImage.Format_RGB32)
    image.fill(QColor(200, 120, 40))
    black = mark((0.25, 0.3, 0.5, 0.5))                                          # 화소 (100, 90)~(200, 150)
    face = mark((0.2, 0.2, 0.6, 0.7), style="mosaic", kind="FACE")               # 검은 상자를 통째로 품는다
    for order in ([black, face], [face, black]):
        painted = pages.paint(image, order)
        assert rgb(painted.pixelColor(150, 120)) == (0, 0, 0)
        assert rgb(painted.pixelColor(90, 70)) != (0, 0, 0)                      # 모자이크만 있는 자리


def test_fractional_box_covers_every_pixel_it_touches():
    """네모 가장자리가 화소 중간에 걸리면 걸친 화소까지 가린다(반올림하면 양끝 한 줄씩 남는다)."""
    image = QImage(100, 100, QImage.Format_RGB32)
    image.fill(Qt.white)
    painted = pages.paint(image, [mark((0.106, 0.106, 0.204, 0.204))])           # 10.6~20.4 화소
    for position in (10, 20):
        assert rgb(painted.pixelColor(position, 15)) == (0, 0, 0) and rgb(painted.pixelColor(15, position)) == (0, 0, 0)
    assert rgb(painted.pixelColor(9, 15)) == (255, 255, 255) and rgb(painted.pixelColor(21, 15)) == (255, 255, 255)


def test_hidden_layers_inside_many_compressed_object_streams(tmp_path):
    import zlib
    base = pdf(tmp_path / "base.pdf", 1).read_bytes()
    filler = zlib.compress(b"<< /Type /Font >> " * 2000)
    widget = zlib.compress(b"<< /Subtype /Widget /FT /Tx /V (HONG) >>")
    streams = b"".join(b"\n9 0 obj << /Type /ObjStm /Filter /FlateDecode >>\nstream\n" + body + b"\nendstream endobj"
                       for body in [filler] * 30 + [widget])
    path = tmp_path / "packed.pdf"
    path.write_bytes(base + streams)
    assert pages.open_source(path).hidden == ("입력란",)


def test_hidden_layers_admit_what_they_could_not_check(tmp_path, monkeypatch):
    """다 풀어 보지 못한 PDF는 '없다'고 하지 않고 확인하지 못했다고 알린다."""
    import zlib
    base = pdf(tmp_path / "base.pdf", 1).read_bytes()

    def packed(*bodies):
        return base + b"".join(b"\n9 0 obj << /Type /ObjStm >>\nstream\n" + body + b"\nendstream endobj" for body in bodies)

    garbled = tmp_path / "garbled.pdf"
    garbled.write_bytes(packed(b"not a flate stream at all"))
    assert pages.open_source(garbled).hidden == ("확인 못 한 부분",)
    big = tmp_path / "big.pdf"
    big.write_bytes(packed(zlib.compress(b"x" * 5000), zlib.compress(b"y" * 5000), zlib.compress(b"<< /Subtype /Widget >>")))
    monkeypatch.setattr(pages, "HIDDEN_SCAN_LIMIT", 6000)
    assert pages.open_source(big).hidden == ("확인 못 한 부분",)       # 상한에서 멈췄다: 뒤의 입력란은 보지 못했다
