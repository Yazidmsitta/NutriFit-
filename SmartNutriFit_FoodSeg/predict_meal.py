"""Run the two local recognition models on one meal image."""
import argparse
from smartnutrifit.recognition import RecognitionPipeline

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image', required=True)
    p.add_argument('--output', required=True, help='New directory; existing directories are refused')
    p.add_argument('--device', default='cuda:0')
    a = p.parse_args()
    result = RecognitionPipeline(device=a.device).predict(a.image, a.output)
    print('Devices:', result['execution'])
    print('Global dish hypothesis:', result['global_dish']['proposal'])
    for instance in result['visible_ingredients']['instances']:
        print(instance['id'], instance['name'], round(instance['score'], 4), instance['uncertainty_reasons'])
    print('Dish uncertainty:', result['global_dish']['uncertainty_reasons'])
    print('Saved:', a.output)

if __name__ == '__main__':
    main()
