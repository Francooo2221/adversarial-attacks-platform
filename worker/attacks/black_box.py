import torch
import torch.nn.functional as F


def _true_class_prob(model, images, labels):
    with torch.no_grad():
        return F.softmax(model(images), dim=1).gather(1, labels.unsqueeze(1)).squeeze(1)


def _accept(model, images, labels, current, candidate, current_prob):
    with torch.no_grad():
        still_correct = model(current).argmax(dim=1) == labels
    candidate_prob = _true_class_prob(model, candidate, labels)
    improved = still_correct & (candidate_prob < current_prob)
    mask = improved.view(-1, 1, 1, 1)
    return torch.where(mask, candidate, current), torch.where(improved, candidate_prob, current_prob)


def simba_attack(model, images, labels, epsilon=0.1, num_iters=100):
    images = images.clone().detach()
    perturbed_images = images.clone()
    current_prob = _true_class_prob(model, perturbed_images, labels)

    for _ in range(num_iters):
        delta = torch.clamp(perturbed_images - images + torch.randn_like(images) * epsilon, -epsilon, epsilon)
        candidate = torch.clamp(images + delta, 0, 1)
        perturbed_images, current_prob = _accept(model, images, labels, perturbed_images, candidate, current_prob)

    return perturbed_images


def square_attack(model, images, labels, epsilon=0.1, num_iters=100, p_init=0.8):
    images = images.clone().detach()
    batch_size, channels, height, width = images.shape
    perturbed_images = images.clone()
    current_prob = _true_class_prob(model, perturbed_images, labels)

    p = p_init

    for iteration in range(num_iters):
        h = int(height * p)
        w = int(width * p)

        if h > 0 and w > 0:
            top = torch.randint(0, max(1, height - h), (1,)).item()
            left = torch.randint(0, max(1, width - w), (1,)).item()
            signs = torch.randint(0, 2, (batch_size, channels, 1, 1), device=images.device) * 2 - 1
            delta = perturbed_images - images
            delta[:, :, top:top+h, left:left+w] = signs * epsilon

            candidate = torch.clamp(images + delta, 0, 1)
            perturbed_images, current_prob = _accept(model, images, labels, perturbed_images, candidate, current_prob)
        p = p * (1 - 1.0 / (100.0 + iteration))

    return perturbed_images
