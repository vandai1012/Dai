"""Danh mục 10 mẫu con trỏ chuột động vật dễ thương và thông số chuẩn."""

from dataclasses import dataclass

SUPPORTED_SIZES: tuple[int, ...] = (32, 48, 64)
PREVIEW_SIZES: tuple[int, ...] = (32, 48, 64, 80)
DEFAULT_SIZE: int = 48

MASTER_CANVAS_SIZE: int = 512
MASTER_HOTSPOT: tuple[int, int] = (28, 28)


@dataclass(frozen=True)
class AnimalCursor:
    """Thông tin hiển thị của một mẫu con trỏ động vật."""

    id: str
    name: str
    tagline: str
    description: str
    accent: str
    card_bg: str
    pointer_color: str


ANIMALS: tuple[AnimalCursor, ...] = (
    AnimalCursor(
        id="meo_cam",
        name="Mèo Cam",
        tagline="Mập ú · Tinh tế",
        description="Bé mèo mướp cam má phúng phính với chiếc mũi hồng nhỏ xinh và ria mép dễ thương.",
        accent="#FB923C",
        card_bg="#3B2518",
        pointer_color="#FF9F43",
    ),
    AnimalCursor(
        id="cun_corgi",
        name="Cún Corgi",
        tagline="Vui vẻ · Lè lưỡi",
        description="Cún Corgi tai vểnh lém lỉnh, nụ cười rạng rỡ cùng chiếc lưỡi hồng lúc nào cũng vui tươi.",
        accent="#F59E0B",
        card_bg="#3A2B18",
        pointer_color="#FBBF24",
    ),
    AnimalCursor(
        id="tho_hong",
        name="Thỏ Hồng",
        tagline="Bánh bèo · Nơ xinh",
        description="Bé thỏ trắng hồng ngọt ngào, một tai gập tinh nghịch điểm thêm chiếc nơ hồng xinh xắn.",
        accent="#F472B6",
        card_bg="#3A1F31",
        pointer_color="#F9A8D4",
    ),
    AnimalCursor(
        id="gau_truc",
        name="Gấu Trúc",
        tagline="Mũm mĩm · Lá trúc",
        description="Gấu trúc tròn vo với đôi mắt long lanh và cành lá trúc xanh mát cài bên tai.",
        accent="#4ADE80",
        card_bg="#1A3229",
        pointer_color="#6EE7B7",
    ),
    AnimalCursor(
        id="cao_nho",
        name="Cáo Nhỏ",
        tagline="Tinh nghịch · Tai nhọn",
        description="Chú cáo cam san hô nhanh nhẹn với hai chùm lông má trắng xốp và chiếc mũi tròn bóng.",
        accent="#F97316",
        card_bg="#3B221B",
        pointer_color="#FB7185",
    ),
    AnimalCursor(
        id="ech_xanh",
        name="Ếch Cốm",
        tagline="Đáng yêu · Mắt to",
        description="Bé ếch xanh cốm tươi tắn, đôi mắt tròn to nhô cao cùng nụ cười thật rộng mang lại niềm vui.",
        accent="#34D399",
        card_bg="#163329",
        pointer_color="#4ADE80",
    ),
    AnimalCursor(
        id="vit_vang",
        name="Vịt Vàng",
        tagline="Mỏ cam · Rạng rỡ",
        description="Vịt con vàng óng với chỏm tóc xoăn ngộ nghĩnh, chiếc mỏ cam bầu bĩnh và đôi má ửng hồng.",
        accent="#FACC15",
        card_bg="#3A3316",
        pointer_color="#FDE047",
    ),
    AnimalCursor(
        id="heo_hong",
        name="Heo Hồng",
        tagline="Ú nu · Mũi tròn",
        description="Bé heo hồng phúng phính với đôi tai gập mềm mại và chiếc mũi bầu bĩnh cực kỳ đáng yêu.",
        accent="#FB7185",
        card_bg="#3C2029",
        pointer_color="#FDA4AF",
    ),
    AnimalCursor(
        id="chim_canh_cut",
        name="Cánh Cụt",
        tagline="Mùa đông · Khăn ấm",
        description="Chim cánh cụt xanh navy ấm áp với khuôn mặt trái tim trắng và chiếc khăn len sọc xanh.",
        accent="#38BDF8",
        card_bg="#182C3F",
        pointer_color="#7DD3FC",
    ),
    AnimalCursor(
        id="capybara",
        name="Capybara",
        tagline="Thư giãn · Quả quýt",
        description="Capybara nâu trà sữa bình tĩnh hết nấc, đội thêm quả quýt vàng mọng có chiếc lá xanh nhỏ.",
        accent="#FBBF24",
        card_bg="#34281E",
        pointer_color="#FDBA74",
    ),
)

_ANIMAL_MAP: dict[str, AnimalCursor] = {animal.id: animal for animal in ANIMALS}


def hotspot_for_size(size: int) -> tuple[int, int]:
    """Quy đổi tọa độ điểm click (hotspot) từ bản vẽ gốc 512×512 sang kích thước đích."""
    if size <= 0:
        raise ValueError(f"Kích thước con trỏ phải > 0, nhận được: {size}")
    scale = size / MASTER_CANVAS_SIZE
    hx = max(0, min(size - 1, round(MASTER_HOTSPOT[0] * scale)))
    hy = max(0, min(size - 1, round(MASTER_HOTSPOT[1] * scale)))
    return (hx, hy)


def get_animal_by_id(animal_id: str) -> AnimalCursor | None:
    """Tìm thông tin con trỏ theo mã định danh."""
    return _ANIMAL_MAP.get(animal_id)
