import torch
import torch.nn.functional as F


def fgsm_attack(model, images, labels, epsilon=0.1):
    images = images.clone().detach().requires_grad_(True)
    
    outputs = model(images)
    loss = F.cross_entropy(outputs, labels)
    
    model.zero_grad()
    loss.backward()
    
    data_grad = images.grad.data
    perturbed_images = images.data + epsilon * data_grad.sign()
    perturbed_images = torch.clamp(perturbed_images, 0, 1)
    
    return perturbed_images


def pgd_attack(model, images, labels, epsilon=0.1, alpha=0.01, num_iter=20):
    return _iterative_attack(model, images, labels, epsilon, alpha, num_iter, random_start=True)


def bim_attack(model, images, labels, epsilon=0.03, alpha=0.01, num_iter=10):
    return _iterative_attack(model, images, labels, epsilon, alpha, num_iter, random_start=False)


def _iterative_attack(model, images, labels, epsilon, alpha, num_iter, random_start):
    perturbed_images = images.clone().detach()
    if random_start:
        perturbed_images = perturbed_images + torch.empty_like(images).uniform_(-epsilon, epsilon)
        perturbed_images = torch.clamp(perturbed_images, 0, 1).detach()

    for _ in range(num_iter):
        perturbed_images.requires_grad = True
        
        outputs = model(perturbed_images)
        loss = F.cross_entropy(outputs, labels)
        
        model.zero_grad()
        loss.backward()
        
        data_grad = perturbed_images.grad.data
        perturbed_images = perturbed_images.detach() + alpha * data_grad.sign()
        delta = torch.clamp(perturbed_images - images, min=-epsilon, max=epsilon)
        perturbed_images = torch.clamp(images + delta, 0, 1).detach()
    
    return perturbed_images


def mim_attack(model, images, labels, epsilon=0.06, alpha=0.01, num_iter=10, decay=1.0):
    perturbed = images.clone().detach()
    momentum = torch.zeros_like(images)

    for _ in range(num_iter):
        perturbed.requires_grad = True
        outputs = model(perturbed)
        loss = F.cross_entropy(outputs, labels)

        model.zero_grad()
        loss.backward()

        grad = perturbed.grad.data
        grad_norm = torch.norm(grad.view(grad.shape[0], -1), p=1, dim=1).view(-1, 1, 1, 1)
        grad_norm[grad_norm == 0] = 1.0
        grad = grad / grad_norm

        momentum = decay * momentum + grad
        update = alpha * momentum.sign()

        perturbed = perturbed.detach() + update
        delta = torch.clamp(perturbed - images, min=-epsilon, max=epsilon)
        perturbed = torch.clamp(images + delta, 0, 1).detach()

    return perturbed
