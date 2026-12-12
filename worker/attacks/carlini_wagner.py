import torch
import torch.nn.functional as F


def carlini_wagner_attack(model, images, labels, c=1.0, learning_rate=0.01, max_iter=100, confidence=0):
    images = images.clone().detach()
    w = torch.atanh((images * 2 - 1) * 0.999999).requires_grad_(True)
    optimizer = torch.optim.Adam([w], lr=learning_rate)

    best_adversarial = images.clone()
    best_l2 = torch.full((images.shape[0],), float("inf"), device=images.device)

    for _ in range(max_iter):
        optimizer.zero_grad()

        perturbed_images = torch.tanh(w) / 2 + 0.5
        l2 = (perturbed_images - images).pow(2).flatten(1).sum(dim=1)

        outputs = model(perturbed_images)
        one_hot_labels = F.one_hot(labels, num_classes=outputs.shape[1]).float()
        real = (one_hot_labels * outputs).sum(dim=1)
        other = ((1.0 - one_hot_labels) * outputs - one_hot_labels * 10000).max(dim=1)[0]

        loss = torch.clamp(real - other, min=-confidence)
        total_loss = (l2 + c * loss).sum()
        total_loss.backward()
        optimizer.step()

        with torch.no_grad():
            improved = ((other - real) > confidence) & (l2 < best_l2)
            best_l2 = torch.where(improved, l2, best_l2)
            best_adversarial[improved] = perturbed_images[improved].detach()

    return best_adversarial
