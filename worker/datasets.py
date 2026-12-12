import os

import numpy as np
from PIL import Image
from torchvision import transforms

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def build_transform(input_size: int) -> transforms.Compose:
    return transforms.Compose([
        transforms.Resize((input_size, input_size)),
        transforms.ToTensor(),
    ])


def _collect_images(path: str) -> list[str]:
    if not os.path.exists(path):
        return []
    images = []
    for root, _, files in os.walk(path):
        for file in files:
            if os.path.splitext(file)[1].lower() in VALID_IMAGE_EXTENSIONS:
                images.append(os.path.join(root, file))
    return images


def _resolve_dataset_root(dataset_path: str) -> str:
    if os.path.exists(os.path.join(dataset_path, "train")) or os.path.exists(os.path.join(dataset_path, "test")):
        return dataset_path
    for root, dirs, _ in os.walk(dataset_path):
        if "train" in dirs or "test" in dirs:
            return root
    return dataset_path


def load_dataset_images(dataset_path: str) -> tuple[list[str], list[str], list[str]]:
    root = _resolve_dataset_root(dataset_path)

    train_images = _collect_images(os.path.join(root, "train"))
    test_images = _collect_images(os.path.join(root, "test"))
    val_images = _collect_images(os.path.join(root, "val"))
    attacked_test_images = _collect_images(os.path.join(root, "attacked_test"))

    eval_images = test_images or val_images
    if not train_images and not eval_images and not attacked_test_images:
        eval_images = _collect_images(root)

    return train_images, eval_images, attacked_test_images


def build_class_index(*image_lists: list[str]) -> dict[str, int]:
    classes = sorted({os.path.basename(os.path.dirname(p)) for images in image_lists for p in images})
    return {class_name: idx for idx, class_name in enumerate(classes)}


def index_by_class_and_name(images: list[str]) -> dict[tuple[str, str], str]:
    return {(os.path.basename(os.path.dirname(p)), os.path.basename(p)): p for p in images}


def load_image_tensor(image_path: str, transform: transforms.Compose, device):
    image = Image.open(image_path).convert("RGB")
    return transform(image).unsqueeze(0).to(device)


def tensor_to_image(tensor) -> Image.Image:
    array = tensor.squeeze().detach().cpu().numpy()
    if array.ndim == 3:
        array = np.transpose(array, (1, 2, 0))
    array = np.clip(array * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(array)
