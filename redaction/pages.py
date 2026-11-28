"""가림 대상 파일의 쪽 그림·가림 칠하기·내보내기. 사진(JPG·PNG·WEBP·BMP)과 PDF.

읽기·쓰기는 파일 변환(file_conversion)의 함수를 그대로 쓴다: 사진은 Qt 이미지 플러그인, PDF는 QImageReader의 pdf reader와
QPdfWriter. PDF 결과는 쪽마다 그림 한 장인 '그림 PDF'라 원래의 글자 층·주석·첨부·작성자 정보가 넘어가지 않는다.
가림은 불투명 화소다(검은 상자, 얼굴은 굵은 모자이크). 원본은 읽기만 한다.
"""
import math
import re
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QMarginsF, QRect, QSize, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter

from file_conversion import (FileConversionError, MAX_SOURCE_BYTES, clean_image, image_reader, pdf_reader, source_format,
                             write_image)

SOURCE_DPI = 200          # PDF 쪽을 그리는 해상도(읽기·보기·내보내기 공통)
MAX_PAGES = 100           # 쪽당 약 2초라 3분 남짓
MAX_LONG_EDGE = 4096      # 쪽 그림 긴 변 상한(글자 따기 엔진의 한 번 읽기 한도와 같다)
JPEG_QUALITY = 92
MOSAIC_MINIMUM = 8        # 모자이크 칸의 가장 작은 크기(화소)
MOSAIC_DIVISIONS = 6      # 모자이크 칸 = 짧은 변 / 6 (얼굴 폭의 1/6 이상으로 굵게)
IMAGE_EXTENSIONS = ("jpg", "png", "webp", "bmp")

# PDF reader는 서식 입력란 값과 주석을 그리지 않는다(2026-11-28 확인). 파일 바이트에서 그 흔적만 찾아 알린다
_WIDGET = re.compile(rb"/Subtype\s*/Widget")
_ANNOTATION = re.compile(rb"/Subtype\s*/(?:Square|Circle|Highlight|Underline|StrikeOut|Squiggly|FreeText|Text|Ink|Stamp"
                         rb"|Line|Polygon|PolyLine|Redact|Caret|FileAttachment)\b")
_OBJECT_STREAM = re.compile(rb"/Type\s*/ObjStm")
HIDDEN_STREAM_LIMIT = 8 << 20      # 객체 묶음 하나를 푸는 상한
HIDDEN_SCAN_LIMIT = 64 << 20       # 한 파일에서 풀어 보는 양의 상한


class RedactionError(ValueError):
    """사용자에게 그대로 보일 문구를 든다."""


@dataclass(frozen=True)
class Source:
    path: Path
    kind: str             # "image" 또는 "pdf"
    extension: str        # jpg·png·webp·bmp·pdf
    pages: int
    stamp: tuple          # (크기, 수정 시각 ns): 읽는 동안 파일이 바뀌었는지 본다
    hidden: tuple = ()    # PDF에 있지만 쪽 그림에 그려지지 않는 것("입력란", "주석")


def _stamp(path):
    status = Path(path).stat()
    return status.st_size, status.st_mtime_ns


def _hidden_layers(path):
    """PDF 바이트에서 입력란·주석의 흔적을 찾는다. 압축된 객체 묶음(ObjStm)도 풀어 본다.

    묶음은 하나씩 풀어 보고 버린다(모아 두면 묶음이 많은 PDF에서 메모리가 터진다). 푼 양이 HIDDEN_SCAN_LIMIT을 넘거나
    풀 수 없는 묶음이 있으면 다 보지 못한 것이므로 "확인 못 한 부분"을 함께 알린다."""
    with open(path, "rb") as stream:
        data = stream.read()
    widget, annotation = bool(_WIDGET.search(data)), bool(_ANNOTATION.search(data))
    unknown, scanned = False, 0
    for match in _OBJECT_STREAM.finditer(data):
        if widget and annotation:
            break
        start = data.find(b"stream", match.end(), match.end() + 4096)
        end = data.find(b"endstream", start)
        if start < 0 or end < 0:
            continue
        if scanned >= HIDDEN_SCAN_LIMIT:
            unknown = True
            break
        try:
            chunk = zlib.decompressobj().decompress(data[start + 6:end].lstrip(b"\r\n"), HIDDEN_STREAM_LIMIT)
        except zlib.error:
            unknown = True          # Flate가 아니거나 암호화된 묶음: 그 안은 보지 못했다
            continue
        scanned += len(chunk)
        widget = widget or bool(_WIDGET.search(chunk))
        annotation = annotation or bool(_ANNOTATION.search(chunk))
    return tuple(name for name, found in (("입력란", widget), ("주석", annotation), ("확인 못 한 부분", unknown)) if found)


def open_source(path) -> Source:
    """받을 수 있는 파일인지 확인한다. 아니면 RedactionError."""
    path = Path(path)
    extension = source_format(path)
    if not path.is_file() or extension not in IMAGE_EXTENSIONS + ("pdf",):
        raise RedactionError("지원하지 않는 형식이에요(사진 JPG·PNG·WEBP·BMP, PDF)")
    try:
        if path.stat().st_size > MAX_SOURCE_BYTES:
            raise RedactionError("100 MB 이하 파일만 가릴 수 있어요")
        if extension == "pdf":
            _, count = pdf_reader(path)
            if count > MAX_PAGES:
                raise RedactionError(f"쪽이 너무 많아요({MAX_PAGES}쪽까지)")
            return Source(path, "pdf", "pdf", count, _stamp(path), _hidden_layers(path))
        image_reader(path)
        return Source(path, "image", extension, 1, _stamp(path))
    except FileConversionError as error:
        raise RedactionError(f"쪽이 너무 많아요({MAX_PAGES}쪽까지)" if "쪽이 너무 많아요" in str(error) else str(error)) from error
    except OSError as error:
        raise RedactionError("파일을 읽을 수 없어요") from error


def unchanged(source: Source) -> bool:
    try:
        return _stamp(source.path) == source.stamp
    except OSError:
        return False


def _page_points(reader):
    """PDF reader가 주는 지금 쪽의 크기(72dpi 포인트)."""
    size = reader.size()
    if size.width() <= 0 or size.height() <= 0:
        raise RedactionError("열 수 없는 PDF예요(암호·손상)")
    return size


def _read_pdf_page(reader, index):
    if index and not reader.jumpToImage(index):
        raise RedactionError("열 수 없는 PDF예요(암호·손상)")
    points = _page_points(reader)
    scale = min(SOURCE_DPI / 72, MAX_LONG_EDGE / max(points.width(), points.height()))
    reader.setScaledSize(QSize(max(1, round(points.width() * scale)), max(1, round(points.height() * scale))))
    image = reader.read()
    if image.isNull():
        raise RedactionError("열 수 없는 PDF예요(암호·손상)")
    return clean_image(image, opaque=True), points      # PDF 쪽은 투명 바탕으로 온다: 흰 종이에 얹는다


def render(source: Source, index: int) -> QImage:
    """쪽 그림. 사진은 EXIF 방향을 바로 세운 그림, PDF는 200dpi(긴 변 4096px까지). 투명이 있으면 ARGB32, 없으면 RGB32."""
    try:
        if source.kind == "pdf":
            reader, _ = pdf_reader(source.path)
            return _read_pdf_page(reader, index)[0]
        image = image_reader(source.path).read()
    except FileConversionError as error:
        raise RedactionError(str(error)) from error
    if image.isNull():
        raise RedactionError("사진을 읽을 수 없어요(손상)")
    return image.convertToFormat(QImage.Format_ARGB32 if image.hasAlphaChannel() else QImage.Format_RGB32)


def to_rgb(image: QImage) -> np.ndarray:
    """글자 따기·얼굴 찾기에 넣을 (H, W, 3) uint8. 투명은 흰 바탕에 얹는다."""
    if image.hasAlphaChannel():
        image = clean_image(image, opaque=True)
    image = image.convertToFormat(QImage.Format_RGB888)
    width, height = image.width(), image.height()
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(height, image.bytesPerLine())
    # 반드시 사본이다. 줄 끝 채움이 없는 폭에서는 잘라 낸 배열이 QImage 버퍼를 그대로 가리켜, 그림이 지워진 뒤 읽으면 죽는다
    return rows[:, :width * 3].reshape(height, width, 3).copy()


def pixel_rect(rect, width, height) -> QRect:
    """0~1 비율 네모가 걸친 화소 전체. 왼쪽·위는 내리고 오른쪽·아래는 올린다(반올림하면 가장자리 한 줄이 남는다)."""
    left, top = max(0, min(width, math.floor(rect[0] * width + 1e-6))), max(0, min(height, math.floor(rect[1] * height + 1e-6)))
    right, bottom = max(0, min(width, math.ceil(rect[2] * width - 1e-6))), max(0, min(height, math.ceil(rect[3] * height - 1e-6)))
    return QRect(left, top, right - left, bottom - top)


def mosaic(image: QImage, area: QRect) -> QImage:
    """그 자리를 굵은 칸의 평균색으로 바꾼 조각(불투명). 칸 = max(8, 짧은 변 / 6) 화소."""
    block = max(MOSAIC_MINIMUM, min(area.width(), area.height()) // MOSAIC_DIVISIONS)
    piece = clean_image(image.copy(area), opaque=True)
    small = piece.scaled(max(1, round(area.width() / block)), max(1, round(area.height() / block)),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return small.scaled(area.size(), Qt.IgnoreAspectRatio, Qt.FastTransformation)


def paint(image: QImage, marks) -> QImage:
    """가린(masked) 상자만 칠한 새 그림. 원래 화소가 남지 않게 그 자리를 통째로 바꿔 쓴다(투명도까지).

    모자이크를 먼저, 검은 상자를 나중에 칠한다. 모자이크는 원본 화소로 만들므로 검은 상자 위에 그리면 가린 것이 섞여 나온다."""
    result = image.copy()
    painter = QPainter(result)
    try:
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        for mark in sorted((m for m in marks if m.masked), key=lambda m: m.style != "mosaic"):
            area = pixel_rect(mark.rect, image.width(), image.height())
            if area.width() <= 0 or area.height() <= 0:
                continue
            if mark.style == "mosaic":
                painter.drawImage(area.topLeft(), mosaic(image, area))
            else:
                painter.fillRect(area, QColor(0, 0, 0, 255))
    finally:
        painter.end()
    return result


def output_name(source: Source) -> str:
    return f"{source.path.stem}_가림.{source.extension}"


def _export_image(source, marks, output):
    painted = paint(render(source, 0), marks)
    opaque = source.extension in ("jpg", "bmp") or not painted.hasAlphaChannel()
    write_image(clean_image(painted, opaque=opaque), output, source.extension, JPEG_QUALITY)   # 픽셀만 새로 그려 EXIF·글 메타데이터를 뗀다


def _export_pdf(source, marks_by_page, output, progress):
    reader, count = pdf_reader(source.path)
    writer = QPdfWriter(str(output))
    writer.setResolution(SOURCE_DPI)
    writer.setCreator("기후노트")
    painter = QPainter()
    sizes = []
    try:
        for index in range(count):
            image, points = _read_pdf_page(reader, index)
            sizes.append((points.width(), points.height()))
            layout = QPageLayout(QPageSize(QSizeF(points.width(), points.height()), QPageSize.Point, "", QPageSize.ExactMatch),
                                 QPageLayout.Portrait, QMarginsF(0, 0, 0, 0), QPageLayout.Point)
            if not writer.setPageLayout(layout):
                raise RedactionError("결과를 확인할 수 없어요")
            if index == 0:
                if not painter.begin(writer):
                    raise RedactionError("저장 폴더에 쓸 수 없어요")
            elif not writer.newPage():
                raise RedactionError("저장 폴더에 쓸 수 없어요")
            painter.drawImage(QRect(0, 0, writer.width(), writer.height()), paint(image, marks_by_page.get(index, ())))
            progress(index)
    finally:
        if painter.isActive():
            painter.end()
    del writer      # PDF의 끝을 기록한 뒤 검사한다
    check, written = pdf_reader(output)
    if written != count:
        raise RedactionError("결과를 확인할 수 없어요")
    for index, (width, height) in enumerate(sizes):
        if index and not check.jumpToImage(index):
            raise RedactionError("결과를 확인할 수 없어요")
        if abs(check.size().width() - width) > 1 or abs(check.size().height() - height) > 1:
            raise RedactionError("결과를 확인할 수 없어요")


def export(source: Source, marks_by_page: dict, stage: Path, progress) -> Path:
    """가린 결과를 stage 폴더에 쓰고 그 경로를 돌려준다. 확정(이름 정하기·옮기기)은 부르는 쪽이 publish_output으로 한다."""
    if not unchanged(source):
        raise RedactionError("파일이 바뀌었어요. 다시 넣어 주세요")
    output = Path(stage) / output_name(source)
    try:
        if source.kind == "pdf":
            _export_pdf(source, marks_by_page, output, progress)
        else:
            _export_image(source, marks_by_page.get(0, ()), output)
            progress(0)
    except FileConversionError as error:
        raise RedactionError(str(error)) from error
    return output
