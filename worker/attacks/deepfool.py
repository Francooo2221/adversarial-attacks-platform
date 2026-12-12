import torch


def deepfool_attack(model, images, labels=None, max_iter=50, overshoot=0.02):
    images = images.clone().detach()
    batch_size = images.shape[0]
    perturbed = images.clone()

    for idx in range(batch_size):
        x = perturbed[idx:idx+1].clone().detach().requires_grad_(True)
        orig = model(x).argmax(dim=1).item()
        if labels is not None and orig != labels[idx].item():
            continue
        r_tot = torch.zeros_like(x)

        for _ in range(max_iter):
            outputs = model(x)
            scores = outputs.squeeze()
            current = scores.argmax().item()
            if current != orig:
                break

            grads = []
            for k in range(len(scores)):
                model.zero_grad()
                score_k = outputs[0, k]
                score_k.backward(retain_graph=True)
                grads.append(x.grad.detach().clone())
                x.grad.zero_()

            f_orig = scores[orig]
            pert = float('inf')
            w = None

            for k in range(len(scores)):
                if k == orig:
                    continue
                w_k = grads[k] - grads[orig]
                f_k = scores[k] - f_orig
                denom = torch.norm(w_k.view(-1)) + 1e-8
                value = abs(f_k.item()) / denom
                if value < pert:
                    pert = value
                    w = w_k

            if w is None:
                break
            r_i = (pert + 1e-4) * w / (torch.norm(w.view(-1)) + 1e-8)
            r_tot = r_tot + r_i
            x = torch.clamp(images[idx:idx+1] + (1 + overshoot) * r_tot, 0, 1).detach().requires_grad_(True)

        perturbed[idx:idx+1] = x.detach()

    return perturbed
