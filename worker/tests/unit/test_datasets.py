from datasets import (
    build_class_index,
    build_transform,
    index_by_class_and_name,
    load_dataset_images,
    load_image_tensor,
    tensor_to_image,
)


def test_load_dataset_images_finds_train_and_test(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2, "sad": 2}, "test": {"happy": 1, "sad": 1}})

    train_images, eval_images, attacked_images = load_dataset_images(str(tmp_path))

    assert len(train_images) == 4
    assert len(eval_images) == 2
    assert attacked_images == []


def test_load_dataset_images_falls_back_to_val_when_test_missing(tmp_path, dataset_dir_factory):
    dataset_dir_factory(tmp_path, {"train": {"happy": 2}, "val": {"happy": 1}})

    _, eval_images, _ = load_dataset_images(str(tmp_path))

    assert len(eval_images) == 1


def test_load_dataset_images_resolves_nested_root(tmp_path, dataset_dir_factory):
    nested_root = tmp_path / "extracted_zip_folder"
    dataset_dir_factory(nested_root, {"train": {"happy": 1}, "test": {"happy": 1}})

    train_images, eval_images, _ = load_dataset_images(str(tmp_path))

    assert len(train_images) == 1
    assert len(eval_images) == 1


def test_build_class_index_is_sorted_and_deduplicated():
    images = ["/x/sad/a.jpg", "/x/happy/b.jpg", "/x/happy/c.jpg"]
    assert build_class_index(images) == {"happy": 0, "sad": 1}


def test_index_by_class_and_name():
    images = ["/x/happy/a.jpg", "/x/sad/b.jpg"]
    index = index_by_class_and_name(images)
    assert index[("happy", "a.jpg")] == "/x/happy/a.jpg"
    assert index[("sad", "b.jpg")] == "/x/sad/b.jpg"


def test_load_image_tensor_is_in_unit_range(tmp_path):
    from PIL import Image

    img_path = tmp_path / "sample.jpg"
    Image.new("RGB", (16, 16), color=(255, 0, 0)).save(img_path)

    transform = build_transform(input_size=8)
    tensor = load_image_tensor(str(img_path), transform, "cpu")

    assert tensor.shape == (1, 3, 8, 8)
    assert tensor.min() >= 0.0
    assert tensor.max() <= 1.0


def test_tensor_to_image_roundtrip(tmp_path):
    from PIL import Image

    img_path = tmp_path / "sample.jpg"
    Image.new("RGB", (16, 16), color=(10, 20, 30)).save(img_path)

    transform = build_transform(input_size=8)
    tensor = load_image_tensor(str(img_path), transform, "cpu")
    image = tensor_to_image(tensor)

    assert image.size == (8, 8)
