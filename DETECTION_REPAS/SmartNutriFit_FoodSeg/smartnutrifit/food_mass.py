"""Reuse the local FoodCNN weight branch and allocate its meal estimate."""
from importlib.util import module_from_spec, spec_from_file_location
from math import isfinite

import numpy as np
import torch
from torchvision import transforms


class FoodMass:
    def __init__(self, folder, device):
        spec = spec_from_file_location('local_foodcnn', folder / 'predict_nutrition.py')
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        self.model = module.DeepWeightCNN()
        state = torch.load(folder / 'best_finetuned_combined_model.pth',
                           map_location='cpu', weights_only=True)
        prefix = 'weight_model.'
        self.model.load_state_dict({key[len(prefix):]: value for key, value in state.items()
                                    if key.startswith(prefix)}, strict=True)
        self.model.to(device).eval()
        self.device = device
        self.prepare = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor()])

    @torch.inference_mode()
    def predict(self, image):
        value = self.model(self.prepare(image).unsqueeze(0).to(self.device)).item()
        if not isfinite(value) or not 0 < value <= 100000:
            raise ValueError('FoodCNN a produit un poids inexploitable.')
        return dict(grams=round(value, 2), device=str(next(self.model.parameters()).device))


def allocate(total_g, masks):
    """Share overlapping pixels once, then apportion integer centigrams."""
    if not masks:
        return {}
    keys = list(masks)
    stack = np.stack([masks[key] for key in keys]).astype(bool)
    count = stack.sum(axis=0)
    occupied = count > 0
    if not occupied.any():
        return {}
    shares = (stack[:, occupied] / count[occupied]).sum(axis=1)
    cents = round(total_g * 100)
    exact = cents * shares / shares.sum()
    assigned = np.floor(exact).astype(int)
    for index in np.argsort(-(exact - assigned), kind='stable')[:cents - assigned.sum()]:
        assigned[index] += 1
    return {key: int(value) / 100 for key, value, share in zip(keys, assigned, shares) if share > 0}
