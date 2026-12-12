import os
import sys

import torch
from torchvision import models

output_path = sys.argv[1] if len(sys.argv) > 1 else "/fixtures/generated/tiny_model.pt"
os.makedirs(os.path.dirname(output_path), exist_ok=True)

torch.manual_seed(0)
model = models.mobilenet_v3_small(weights=None, num_classes=2)
torch.save(model, output_path)
os.chmod(os.path.dirname(output_path), 0o777)
os.chmod(output_path, 0o666)
print(f"Zapisano model testowy: {output_path} ({os.path.getsize(output_path) // 1024} KB)")
