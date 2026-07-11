# Cost-Optimized Strengthening of Directed Networks

## Overview
This repository contains the implementation and analysis for the project "Cost-Optimized Strengthening of Directed Networks" developed for the IE211 course. The project focuses on improving the resilience of directed network graphs against failures through strategic edge additions under strict budget constraints.

## Project Structure
- `viz_1.py`: The core Python application containing the network simulation algorithms and interactive visualization logic.
- `IE211_report_final.pdf`: The comprehensive project report detailing the theoretical background, methodology, and experimental results.
- `Cost-Optimized-Strengthening-of-Directed-Networks_Final.pdf`: Final presentation and summary documentation of the project objectives and findings.

## Features
- **Network Assessment**: Calculates Maximum Flow and Minimum Cut (using the Edmonds-Karp algorithm) to identify network bottlenecks and vulnerabilities.
- **Interactive Visualization**: Provides step-by-step graphical simulations using Matplotlib and NetworkX, highlighting active flows, removed links, and newly added connections.
- **Cost-Benefit Analysis**: Implements budget-constrained optimization to heal disconnected or vulnerable networks by adding the most cost-effective potential links.
- **Resilience Testing**: Simulates failures on critical bottleneck edges and demonstrates the network's ability to reroute traffic through newly added connections.

## Usage
The application operates as an interactive command-line tool with graphical output. 

### Prerequisites
Ensure you have Python installed along with the required dependencies:
```bash
pip install networkx matplotlib
```

### Execution
Run the main script from your terminal:
```bash
python viz_1.py
```

Upon execution, the program will prompt you to select an operation mode:
1. **Strengthen Existing [S]**: Input an existing network structure and potential new links to heal bottlenecks.
2. **Create New [C]**: Input a set of feasible links. The program will construct a minimum spanning skeleton and optimize the remaining budget to maximize flow capacity.

Follow the on-screen prompts to specify the source node, sink node, network edges, distances, and total budget. The application will render an interactive window to display the progressive stages of network analysis and healing.

## Methodology
The core optimization relies on identifying the minimum cut of the network, which represents the highest vulnerability point. When this cut fails, the network becomes disconnected. The algorithm then evaluates potential new edges that bridge the separated components, selecting the most cost-efficient options relative to their distance and the remaining project budget. The cost function is defined as `Cost = 5000 + 150 * Distance`.
