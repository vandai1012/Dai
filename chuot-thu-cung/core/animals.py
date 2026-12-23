"""Danh mục 15 mẫu con trỏ chuột động vật dễ thương & linh thú huyền thoại."""

from dataclasses import dataclass

SUPPORTED_SIZES: tuple[int, ...] = (32, 48, 64)
PREVIEW_SIZES: tuple[int, ...] = (32, 48, 64, 80)
DEFAULT_SIZE: int = 48

MASTER_CANVAS_SIZE: int = 512
MASTER_HOTSPOT: tuple[int, int] = (28, 28)

CATEGORY_CUTE: str = "cute"
CATEGORY_MYTHICAL: str = "mythical"
CATEGORIES: tuple[tuple[str, str], ...] = (
    (CATEGORY_CUTE, "Thú cưng"),
    (CATEGORY_MYTHICAL, "Huyền thoại"),
)


@dataclass(frozen=True)
class AnimalCursor:
    """Thông tin hiển thị của một mẫu con trỏ động vật hoặc linh thú."""

    id: str
    name: str
    tagline: str
    description: str
    accent: str
    card_bg: str
    pointer_color: str
    category: str = CATEGORY_CUTE


ANIMALS: tuple[AnimalCursor, ...] = (
    AnimalCursor(
        id="meo_cam",
        name="Mèo Cam",
        tagline="Mập ú · Tinh tế",
        description="Bé mèo mướp cam má phúng phính với chiếc mũi hồng nhỏ xinh và ria mép dễ thương.",
        accent="#FB923C",
        card_bg="#3B2518",
        pointer_color="#FF9F43",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="cun_corgi",
        name="Cún Corgi",
        tagline="Vui vẻ · Lè lưỡi",
        description="Cún Corgi tai vểnh lém lỉnh, nụ cười rạng rỡ cùng chiếc lưỡi hồng lúc nào cũng vui tươi.",
        accent="#F59E0B",
        card_bg="#3A2B18",
        pointer_color="#FBBF24",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="tho_hong",
        name="Thỏ Hồng",
        tagline="Bánh bèo · Nơ xinh",
        description="Bé thỏ trắng hồng ngọt ngào, một tai gập tinh nghịch điểm thêm chiếc nơ hồng xinh xắn.",
        accent="#F472B6",
        card_bg="#3A1F31",
        pointer_color="#F9A8D4",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="gau_truc",
        name="Gấu Trúc",
        tagline="Mũm mĩm · Lá trúc",
        description="Gấu trúc tròn vo với đôi mắt long lanh và cành lá trúc xanh mát cài bên tai.",
        accent="#4ADE80",
        card_bg="#1A3229",
        pointer_color="#6EE7B7",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="cao_nho",
        name="Cáo Nhỏ",
        tagline="Tinh nghịch · Tai nhọn",
        description="Chú cáo cam san hô nhanh nhẹn với hai chùm lông má trắng xốp và chiếc mũi tròn bóng.",
        accent="#F97316",
        card_bg="#3B221B",
        pointer_color="#FB7185",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="ech_xanh",
        name="Ếch Cốm",
        tagline="Đáng yêu · Mắt to",
        description="Bé ếch xanh cốm tươi tắn, đôi mắt tròn to nhô cao cùng nụ cười thật rộng mang lại niềm vui.",
        accent="#34D399",
        card_bg="#163329",
        pointer_color="#4ADE80",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="vit_vang",
        name="Vịt Vàng",
        tagline="Mỏ cam · Rạng rỡ",
        description="Vịt con vàng óng với chỏm tóc xoăn ngộ nghĩnh, chiếc mỏ cam bầu bĩnh và đôi má ửng hồng.",
        accent="#FACC15",
        card_bg="#3A3316",
        pointer_color="#FDE047",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="heo_hong",
        name="Heo Hồng",
        tagline="Ú nu · Mũi tròn",
        description="Bé heo hồng phúng phính với đôi tai gập mềm mại và chiếc mũi bầu bĩnh cực kỳ đáng yêu.",
        accent="#FB7185",
        card_bg="#3C2029",
        pointer_color="#FDA4AF",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="chim_canh_cut",
        name="Cánh Cụt",
        tagline="Mùa đông · Khăn ấm",
        description="Chim cánh cụt xanh navy ấm áp với khuôn mặt trái tim trắng và chiếc khăn len sọc xanh.",
        accent="#38BDF8",
        card_bg="#182C3F",
        pointer_color="#7DD3FC",
        category=CATEGORY_CUTE,
    ),
    AnimalCursor(
        id="capybara",
        name="Capybara",
        tagline="Thư giãn · Quả quýt",
        description="Capybara nâu trà sữa bình tĩnh hết nấc, đội thêm quả quýt vàng mọng có chiếc lá xanh nhỏ.",
        accent="#FBBF24",
        card_bg="#34281E",
        pointer_color="#FDBA74",
        category=CATEGORY_CUTE,
    ),
    # 5 linh thú huyền thoại dễ thương
    AnimalCursor(
        id="rong_con",
        name="Rồng Con",
        tagline="Uy nghiêm · Sừng vàng",
        description="Bé rồng xanh ngọc đáng yêu với cặp sừng vàng óng, viên ngọc trán lấp lánh và chiếc răng nanh nhỏ xíu.",
        accent="#10B981",
        card_bg="#12332A",
        pointer_color="#34D399",
        category=CATEGORY_MYTHICAL,
    ),
    AnimalCursor(
        id="ky_lan",
        name="Kỳ Lân",
        tagline="Cầu vồng · Sừng xoắn",
        description="Chú kỳ lân trắng ngọc mộng mơ với chiếc sừng xoắn vàng lấp lánh và bờm tóc cầu vồng pastel.",
        accent="#C084FC",
        card_bg="#2D1E3F",
        pointer_color="#E879F9",
        category=CATEGORY_MYTHICAL,
    ),
    AnimalCursor(
        id="phuong_hoang",
        name="Phượng Hoàng",
        tagline="Lửa thiêng · Lông vũ",
        description="Phượng hoàng lửa rực rỡ phiên bản chibi với mào lông vũ đỏ vàng kiêu sa và ánh mắt long lanh.",
        accent="#FB7185",
        card_bg="#3D1A22",
        pointer_color="#FB923C",
        category=CATEGORY_MYTHICAL,
    ),
    AnimalCursor(
        id="cuu_vi_ho",
        name="Cửu Vĩ Hồ",
        tagline="Hồ ly · Ấn đỏ",
        description="Bé hồ ly trắng tinh khôi với đôi tai viền đỏ son, dấu ấn thần thoại trên trán và chùm đuôi bông huyền ảo.",
        accent="#F87171",
        card_bg="#3B1C24",
        pointer_color="#FCA5A5",
        category=CATEGORY_MYTHICAL,
    ),
    AnimalCursor(
        id="bach_ho",
        name="Bạch Hổ",
        tagline="Thần thú · Ấn Vương",
        description="Thần thú Bạch Hổ lông trắng xanh băng uy nghi với chữ Vương trên trán và đôi mắt xanh lấp lánh.",
        accent="#38BDF8",
        card_bg="#152C44",
        pointer_color="#7DD3FC",
        category=CATEGORY_MYTHICAL,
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


def get_animals_by_category(category: str) -> tuple[AnimalCursor, ...]:
    """Lấy danh sách mẫu con trỏ thuộc nhóm 'cute' hoặc 'mythical'."""
    return tuple(animal for animal in ANIMALS if animal.category == category)
