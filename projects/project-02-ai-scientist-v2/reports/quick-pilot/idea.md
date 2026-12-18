# Matched-Gradient-Budget Adversarial Transfer

## Idea
Do transformed-view gradients improve adversarial transfer when attacks use the same number of gradient evaluations? Compare a single-view momentum attack with two-view gradient averaging at equal per-image budgets. A small CIFAR-10 pilot can measure transfer success against a held-out classifier while keeping the perturbation bound fixed.

## Minimal experiment
Use pretrained CIFAR-10 ResNet20 as the surrogate and MobileNetV2 as the target. Compare the two attack variants at budgets of 20 and 40 gradient evaluations on a small, class-balanced test subset. Record target attack success, gradient counts, and maximum $L_\infty$ perturbation. This pilot is descriptive and does not establish statistical significance.
