import networkx as nx
import matplotlib.pyplot as plt
from networkx.algorithms.flow import edmonds_karp
import time


# 1. HELPER FUNCTIONS & VISUALIZATION


def get_edge_input(prompt_text, weighted=False):
    """
    Robust input handler.
    """
    edges = []
    print(f"\n{prompt_text}")
    print("Format: node1 node2" +
          (" weight" if weighted else "") + " (or type 'done')")

    while True:
        entry = input("> ").strip()
        if entry.lower() == 'done':
            break

        parts = entry.split()
        if len(parts) < 2:
            print("Invalid format. Needs at least two nodes.")
            continue

        u, v = parts[0], parts[1]
        w = 1.0

        if weighted and len(parts) >= 3:
            try:
                w = float(parts[2])
            except ValueError:
                print("Weight must be a number. Entry ignored.")
                continue
        elif weighted and len(parts) < 3:
            print("Weight missing. Entry ignored.")
            continue

        edges.append((u, v, w))
    return edges


def calculate_cost(distance):
    return 5000 + (150 * distance)


def generate_zigzag_layout(G, source, sink):
    """
    Generates a Left-to-Right layout but enforces a strict vertical Zig-Zag.
    """
    try:
        distances = nx.single_source_shortest_path_length(G, source)
    except Exception:
        distances = {n: 0 for n in G.nodes()}

    # Handle disconnected nodes
    max_dist = max(distances.values()) if distances else 0
    for n in G.nodes():
        if n not in distances:
            distances[n] = max(1, max_dist // 2)

    distances[source] = 0
    distances[sink] = max(distances.values()) + 1

    for node, layer_idx in distances.items():
        G.nodes[node]['subset'] = layer_idx

    # 1. Base Layout: Left-to-Right (align='vertical' does this in multipartite)
    pos = nx.multipartite_layout(
        G, subset_key='subset', align='vertical', scale=2)

    # 2. Apply Strict Zig-Zag
    shift_amount = 0.4  # How much to move up/down

    for node, coords in pos.items():
        if node == source or node == sink:
            continue  # Keep Source/Sink centered

        layer = distances.get(node, 0)

        # If Layer is ODD -> Shift UP, EVEN -> Shift DOWN
        if layer % 2 != 0:
            coords[1] += shift_amount
        else:
            coords[1] -= shift_amount

    return pos


def draw_network_state(ax, G, pos, traversed, removed, added, current_cut, title, source, sink, budget_log=[], show_new_labels=True):
    ax.clear()
    ax.set_title(title, fontsize=14, fontweight='bold', pad=20)
    ax.axis('off')

    # Nodes
    color_map = []
    for node in G.nodes():
        if node == source:
            color_map.append('#90EE90')
        elif node == sink:
            color_map.append('#FFB6C1')
        else:
            color_map.append('lightblue')

    nx.draw_networkx_nodes(G, pos, node_color=color_map,
                           node_size=800, edgecolors='black', ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=10, ax=ax)

    # Edges
    all_edges = G.edges()
    cut_viz_edges = set(current_cut) if current_cut else set()
    special_edges = set(traversed) | set(added) | set(removed) | cut_viz_edges
    normal_edges = [e for e in all_edges if e not in special_edges]

    # 1. Normal (Gray)
    if normal_edges:
        nx.draw_networkx_edges(G, pos, edgelist=normal_edges,
                               edge_color='gray', width=1.5, arrows=True, arrowsize=20, ax=ax)

    # 2. Removed (Red Dotted)
    if removed:
        nx.draw_networkx_edges(G, pos, edgelist=list(
            removed), edge_color='red', width=2, style='dotted', arrows=True, arrowsize=20, ax=ax)

    # 3. Added (Green)
    if added:
        added_to_draw = [e for e in added if e not in cut_viz_edges]
        if added_to_draw:
            nx.draw_networkx_edges(G, pos, edgelist=list(
                added_to_draw), edge_color='green', width=2.5, arrows=True, arrowsize=20, ax=ax)
            if show_new_labels:
                added_labels = {e: "NEW" for e in added_to_draw}
                nx.draw_networkx_edge_labels(
                    G, pos, edge_labels=added_labels, font_color='green', label_pos=0.3, ax=ax)

    # 4. Current Min-Cut (Red Dashed)
    if cut_viz_edges:
        nx.draw_networkx_edges(G, pos, edgelist=list(
            cut_viz_edges), edge_color='red', width=2, style='dashed', arrows=True, arrowsize=20, ax=ax)
        cut_labels = {e: "CUT" for e in cut_viz_edges}
        nx.draw_networkx_edge_labels(
            G, pos, edge_labels=cut_labels, font_color='red', label_pos=0.6, ax=ax)

    # 5. Active Flow (Black)
    if traversed:
        nx.draw_networkx_edges(G, pos, edgelist=list(
            traversed), edge_color='black', width=3, arrows=True, arrowsize=25, ax=ax)

    # Budget Log
    if budget_log:
        display_log = budget_log[-12:]
        log_text = "BUDGET LOG:\n" + "-"*25 + "\n"
        log_text += "\n".join(display_log)
        if cut_viz_edges:
            cut_list = ", ".join([f"{u}->{v}" for u, v in cut_viz_edges])
            log_text += f"\n--- CURRENT CUT ---\n{cut_list}\n"

        ax.text(0.02, 0.98, log_text, transform=ax.transAxes, fontsize=9, fontfamily='monospace',
                verticalalignment='top', bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))


def animate_packet(ax, G, pos, path, removed_edges, added_edges, current_cut, title, source, sink, budget_log=[], stop_at_break=False, show_labels=True, trace_path=True):
    """
    Simulates packet flow through the network.
    """
    traversed = set()
    if not path:
        return

    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]

        if (u, v) in removed_edges and stop_at_break:
            display_traversed = traversed if trace_path else set()
            draw_network_state(ax, G, pos, display_traversed, removed_edges, added_edges, current_cut,
                               title + " - FAILURE", source, sink, budget_log, show_new_labels=show_labels)

            x_mid, y_mid = (pos[u][0] + pos[v][0]) / \
                2, (pos[u][1] + pos[v][1]) / 2
            ax.text(x_mid, y_mid, " BLOCKED ", fontsize=10, color='white', fontweight='bold',
                    ha='center', va='center', bbox=dict(boxstyle="square,pad=0.4", fc="red", ec="darkred"))
            plt.pause(2.0)
            return False

        x0, y0 = pos[u]
        x1, y1 = pos[v]
        steps = 10
        for st in range(steps + 1):
            x = x0 + (x1 - x0) * (st / steps)
            y = y0 + (y1 - y0) * (st / steps)
            display_traversed = traversed if trace_path else set()
            draw_network_state(ax, G, pos, display_traversed, removed_edges, added_edges,
                               current_cut, title, source, sink, budget_log, show_new_labels=show_labels)
            ax.plot([x], [y], 'bo', markersize=10)
            plt.pause(0.01)
        traversed.add((u, v))

    display_traversed = traversed if trace_path else set()
    draw_network_state(ax, G, pos, display_traversed, removed_edges, added_edges, current_cut,
                       title + " - ARRIVED", source, sink, budget_log, show_new_labels=show_labels)
    plt.pause(1.5)
    return True


def animate_link_addition(ax, G_viz, pos, removed_edges, added_edges_before, new_edge, current_cut, source, sink, budget_log):
    added_edges_after = added_edges_before.copy()
    added_edges_after.add(new_edge)
    flicker_colors = ['lime', 'green']
    for color in flicker_colors * 3:
        draw_network_state(ax, G_viz, pos, set(), removed_edges, added_edges_after, current_cut,
                           "Phase: Link Installing...", source, sink, budget_log, show_new_labels=False)
        nx.draw_networkx_edges(G_viz, pos, edgelist=[
                               new_edge], edge_color=color, width=4, arrows=True, arrowsize=25, ax=ax)
        plt.pause(0.3)
    draw_network_state(ax, G_viz, pos, set(), removed_edges, added_edges_after,
                       current_cut, "Phase: Link Added", source, sink, budget_log, show_new_labels=True)
    plt.pause(1.0)
    return added_edges_after


# 2. MAIN LOGIC


def get_min_cut_partition(G, source, sink):
    try:
        if not nx.has_path(G, source, sink):
            raise nx.NetworkXNoPath
        ccut_val, partition = nx.minimum_cut(
            G, source, sink,
            capacity='capacity',
            flow_func=edmonds_karp
        )
        reachable, unreachable = partition
        if source not in reachable:
            reachable, unreachable = unreachable, reachable
        return reachable, unreachable
    except Exception:
        try:
            reachable_bfs = set(nx.bfs_tree(G, source).nodes())
        except:
            reachable_bfs = {source} if source in G else set()
        unreachable_bfs = set(G.nodes()) - reachable_bfs
        return reachable_bfs, unreachable_bfs


def get_min_cut_edges(G, source, sink):
    final_cut_edges = set()
    reachable, unreachable = get_min_cut_partition(G, source, sink)
    for u in reachable:
        for v in G.neighbors(u):
            if v in unreachable:
                final_cut_edges.add((u, v))
    return final_cut_edges


def main():
    print("********** Self Healing Network Development **********")
    print("What would you like to do?")
    what_to_do = input(
        "[S]trengthen existing or [C]reate new? ").strip().lower()
    while what_to_do not in ['s', 'c']:
        what_to_do = input("Invalid input. Enter 's' or 'c': ").strip().lower()

    source = input("Enter the Source node ID: ").strip()
    sink = input("Enter the Sink node ID: ").strip()

    plt.ion()

    # CASE 1: STRENGTHEN EXISTING

    if what_to_do == 's':
        raw_edges = get_edge_input(
            "Enter existing network edges (unweighted):", weighted=False)
        G_initial = nx.DiGraph()
        G_initial.add_node(source)
        G_initial.add_node(sink)
        for u, v, _ in raw_edges:
            G_initial.add_edge(u, v, capacity=1.0)

        try:
            initial_flow_val = nx.maximum_flow_value(
                G_initial, source, sink, flow_func=edmonds_karp)
        except:
            initial_flow_val = 0

        print("\n>>> Displaying Network and Analysis Stages... (Check Popup Window)")
        pos = generate_zigzag_layout(G_initial, source, sink)
        fig, ax = plt.subplots(figsize=(12, 7))
        plt.subplots_adjust(left=0.1)

        # Phase 1
        path = []
        try:
            path = nx.shortest_path(G_initial, source, sink)
            animate_packet(ax, G_initial, pos, path, set(), set(), set(
            ), "Phase 1: Normal Traversal (S to T)", source, sink)
        except nx.NetworkXNoPath:
            draw_network_state(ax, G_initial, pos, set(), set(
            ), set(), set(), "Phase 1: No Path Exists", source, sink)
            plt.pause(3)
            path = []

        # Phase 2
        initial_min_cut_edges = get_min_cut_edges(G_initial, source, sink)
        if initial_min_cut_edges:
            G_sim = G_initial.copy()
            for u, v in initial_min_cut_edges:
                if G_sim.has_edge(u, v):
                    G_sim.remove_edge(u, v)
            if path:
                animate_packet(ax, G_sim, pos, path, initial_min_cut_edges, set(
                ), initial_min_cut_edges, "Phase 2: Min-Cut Failure Analysis", source, sink, stop_at_break=True)
            else:
                draw_network_state(ax, G_sim, pos, set(), initial_min_cut_edges, set(
                ), initial_min_cut_edges, "Phase 2: Min-Cut Failure Analysis (Disconnected)", source, sink)
                plt.pause(2)
        else:
            print("Network is already disconnected or Min-Cut cannot be determined.")

        # Phase 3
        raw_potential = get_edge_input(
            "Enter potential NEW links with distance:", weighted=True)
        cost_list = []
        for u, v, dist in raw_potential:
            cost_list.append([(u, v), calculate_cost(dist)])

        try:
            budget = int(input("What is the project budget? "))
        except ValueError:
            budget = 10000

        budget_log = [f"Initial Budget: {budget}"]
        added_edges = set()
        G_viz = G_initial.copy()
        current_cut_viz = get_min_cut_edges(G_viz, source, sink)

        draw_network_state(ax, G_viz, pos, set(), set(), set(
        ), current_cut_viz, "Phase 3: Initiating Repair", source, sink, budget_log)
        plt.pause(1.5)

        while budget > 0:
            reachable, unreachable = get_min_cut_partition(G_viz, source, sink)
            current_min_cut_edges = get_min_cut_edges(G_viz, source, sink)
            crossing = [x for x in cost_list if x[0][0]
                        in reachable and x[0][1] in unreachable]

            if not crossing:
                budget_log.append("No links across cut.")
                draw_network_state(ax, G_viz, pos, set(), set(), added_edges, current_min_cut_edges,
                                   "Phase 3: Stopped (No relevant link)", source, sink, budget_log)
                plt.pause(1.5)
                break

            best = min(crossing, key=lambda x: x[1])
            u_new, v_new = best[0]
            cost = best[1]
            new_edge = (u_new, v_new)

            draw_network_state(ax, G_viz, pos, set(), set(), added_edges, current_min_cut_edges,
                               "Phase 3: Bottleneck Identified (Red)", source, sink, budget_log, show_new_labels=True)
            plt.pause(1.0)

            if budget >= cost:
                budget -= cost
                G_viz.add_edge(u_new, v_new, capacity=1.0)
                added_edges = animate_link_addition(ax, G_viz, pos, set(
                ), added_edges, new_edge, current_min_cut_edges, source, sink, budget_log)
                budget_log.append(f"Added {u_new}->{v_new} (${cost:.0f})")
                budget_log.append(f"Funds: {budget:.0f}")
                cost_list.remove(best)
            else:
                budget_log.append("Budget Insufficient.")
                break

        # Phase 4
        final_flow_val = nx.maximum_flow_value(
            G_viz, source, sink, flow_func=edmonds_karp)
        final_cut_edges = get_min_cut_edges(G_viz, source, sink)

        draw_network_state(ax, G_viz, pos, set(), set(), added_edges, set(
        ), "Phase 4: Full Graph Traversal (Healed)", source, sink, budget_log)
        try:
            final_path = nx.shortest_path(G_viz, source, sink)
            animate_packet(ax, G_viz, pos, final_path, set(), added_edges, set(
            ), "Phase 4: Full Graph Traversal (Healed)", source, sink, budget_log, trace_path=False)
        except nx.NetworkXNoPath:
            print("Final check: No path exists.")
        plt.pause(1)

        # Phase 5
        if initial_min_cut_edges:
            print("\n>>> Running Resilience Test...")
            G_resilience = G_viz.copy()
            for u, v in initial_min_cut_edges:
                if G_resilience.has_edge(u, v):
                    G_resilience.remove_edge(u, v)
            try:
                reroute_path = nx.shortest_path(G_resilience, source, sink)
                animate_packet(ax, G_viz, pos, reroute_path, initial_min_cut_edges, added_edges, set(
                ), "Phase 5: Resilience Test (Rerouting via New Links)", source, sink, budget_log, trace_path=False)
            except nx.NetworkXNoPath:
                draw_network_state(ax, G_viz, pos, set(), initial_min_cut_edges, added_edges, set(
                ), "Phase 5: Resilience Failed (Still No Path)", source, sink, budget_log)

        print("\n" + "="*40)
        print("          FINAL RESULT ANALYSIS          ")
        print("="*40)
        print(f"Initial Min Cut Capacity : {initial_flow_val:.2f}")
        print(f"Final Min Cut Capacity   : {final_flow_val:.2f}")
        print(
            f"Improvement              : +{final_flow_val - initial_flow_val:.2f}")
        print(f"Final Min Cut Edges      : {list(final_cut_edges)}")
        print("="*40)
        plt.show()

    # CASE 2: CREATE NEW (Separated Logic)

    else:
        raw_edges_with_weights = get_edge_input(
            "Enter feasible links and distance:", weighted=True)

        all_nodes = {source, sink}
        for u, v, _ in raw_edges_with_weights:
            all_nodes.add(u)
            all_nodes.add(v)

        try:
            budget = int(input("What is the budget? "))
        except ValueError:
            budget = 10000

        # 1. Build Full Potential Graph to find MST
        G_full = nx.DiGraph()
        G_full.add_nodes_from(all_nodes)
        for u, v, w in raw_edges_with_weights:
            G_full.add_edge(u, v, weight=w)

        pos = generate_zigzag_layout(G_full, source, sink)

        # 2. Construct MST (Skeleton)
        try:
            msa = nx.minimum_spanning_arborescence(G_full)
            # Set capacity for flow algo
            for u, v in msa.edges():
                msa[u][v]['capacity'] = 1.0
        except:
            print("Graph not fully connected, starting with empty skeleton.")
            msa = nx.DiGraph()
            msa.add_nodes_from(all_nodes)

        # 3. Identify Potential Links (Total - Skeleton)
        potential_links = []
        msa_edges = set(msa.edges())
        for u, v, w in raw_edges_with_weights:
            if (u, v) not in msa_edges:
                c = calculate_cost(w)
                potential_links.append([(u, v), c])

        fig, ax = plt.subplots(figsize=(12, 7))
        plt.subplots_adjust(left=0.1)

        budget_log = [f"Initial Budget: {budget}"]
        # Start with EMPTY added_edges so Skeleton edges appear Black/Gray
        added_edges = set()
        G_curr = msa.copy()

        try:
            initial_flow_val = nx.maximum_flow_value(
                G_curr, source, sink, flow_func=edmonds_karp)
        except:
            initial_flow_val = 0

        initial_cut_edges = get_min_cut_edges(G_curr, source, sink)

        # Phase 1: Initial Traversal on Skeleton
        path = []
        try:
            path = nx.shortest_path(G_curr, source, sink)
            animate_packet(ax, G_curr, pos, path, set(), added_edges, set(
            ), "Phase 1: Normal Traversal (MST Skeleton)", source, sink)
        except nx.NetworkXNoPath:
            draw_network_state(ax, G_curr, pos, set(), set(), added_edges, set(
            ), "Phase 1: No Path Exists (MST Disconnected)", source, sink, budget_log)
            plt.pause(2)

        #  Phase 2: Failure Analysis
        if initial_cut_edges:
            G_sim = G_curr.copy()
            for u, v in initial_cut_edges:
                if G_sim.has_edge(u, v):
                    G_sim.remove_edge(u, v)

            if path:
                animate_packet(ax, G_sim, pos, path, initial_cut_edges, added_edges, initial_cut_edges,
                               "Phase 2: Min-Cut Failure Analysis", source, sink, stop_at_break=True)
            else:
                draw_network_state(ax, G_sim, pos, set(), initial_cut_edges, added_edges,
                                   initial_cut_edges, "Phase 2: Min-Cut Failure Analysis", source, sink, budget_log)
                plt.pause(2)

        # Phase 3: Healing (Using Potential Edges)
        while budget > 0:
            reachable, unreachable = get_min_cut_partition(
                G_curr, source, sink)
            current_min_cut_edges = get_min_cut_edges(G_curr, source, sink)
            crossing = [x for x in potential_links if x[0]
                        [0] in reachable and x[0][1] in unreachable]

            if not crossing:
                budget_log.append(
                    "No more suitable crossing links. Healing stopped.")
                break

            best = min(crossing, key=lambda x: x[1])
            u_n, v_n = best[0]
            c = best[1]
            new_edge = (u_n, v_n)

            draw_network_state(ax, G_curr, pos, set(), set(), added_edges, current_min_cut_edges,
                               "Phase 3: Bottleneck Identified (Red)", source, sink, budget_log)
            plt.pause(1.0)

            if budget >= c:
                budget -= c
                G_curr.add_edge(u_n, v_n, capacity=1.0)
                # Now we add to added_edges so it turns GREEN
                added_edges = animate_link_addition(ax, G_curr, pos, set(
                ), added_edges, new_edge, current_min_cut_edges, source, sink, budget_log)
                budget_log.append(f"Added {u_n}->{v_n} (${c:.0f})")
                budget_log.append(f"Funds: {budget:.0f}")
                potential_links.remove(best)
            else:
                budget_log.append("Budget Insufficient.")
                break

        #  Phase 4: Final Flow
        final_flow_val = nx.maximum_flow_value(
            G_curr, source, sink, flow_func=edmonds_karp)
        final_min_cut = get_min_cut_edges(G_curr, source, sink)

        draw_network_state(ax, G_curr, pos, set(), set(), added_edges, set(
        ), "Phase 4: Full Graph Traversal", source, sink, budget_log)
        try:
            final_path = nx.shortest_path(G_curr, source, sink)
            animate_packet(ax, G_curr, pos, final_path, set(), added_edges, set(
            ), "Phase 4: Full Graph Traversal", source, sink, budget_log, trace_path=False)
        except:
            pass

        # Phase 5: Resilience
        if initial_cut_edges:
            G_res = G_curr.copy()
            for u, v in initial_cut_edges:
                if G_res.has_edge(u, v):
                    G_res.remove_edge(u, v)
            try:
                reroute = nx.shortest_path(G_res, source, sink)
                animate_packet(ax, G_curr, pos, reroute, initial_cut_edges, added_edges, set(
                ), "Phase 5: Resilience Test", source, sink, budget_log, trace_path=False)
            except nx.NetworkXNoPath:
                draw_network_state(ax, G_curr, pos, set(), initial_cut_edges, added_edges, set(
                ), "Phase 5: Resilience Failed", source, sink, budget_log)

        print("\n" + "="*40)
        print("          FINAL RESULT ANALYSIS          ")
        print("="*40)
        print(f"Initial Skeleton Capacity: {initial_flow_val:.2f}")
        print(f"Final Network Capacity   : {final_flow_val:.2f}")
        print(
            f"Improvement              : +{final_flow_val - initial_flow_val:.2f}")
        print(f"Final Min Cut Edges      : {list(final_min_cut)}")
        print("="*40)
        plt.show()


if __name__ == "__main__":
    main()
