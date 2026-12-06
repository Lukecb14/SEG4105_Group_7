import random
import statistics
import csv
import os

NUM_SIMULATIONS = 10_000
random.seed(67)

# Each task: (name, optimistic_months, most_likely_months, pessimistic_months, predecessors)
# Durations derived from the Phase 1 milestones and schedule
tasks = [
    # Task name                                    O    ML    P     Predecessors
    # Durations based on Phase 1 milestones: 12-month plan, $200k budget
    ("Requirements Gathering & Approval",        0.5,  1.0,  2.0,  []),                                      # Month 0-1
    ("System Design & Database Schema",           0.5,  1.0,  2.0,  ["Requirements Gathering & Approval"]),   # Month 1-2
    ("Shipment Tracking Module Development",      3.0,  4.0,  6.0,  ["System Design & Database Schema"]),     # Month 2-6
    ("Driver-Delegation Module Development",      3.0,  4.0,  6.0,  ["System Design & Database Schema"]),     # Month 2-6 (parallel)
    ("Delivery Confirmation & Alerts Module",     2.0,  3.0,  5.0,  ["System Design & Database Schema"]),     # Month 2-5 (parallel)
    ("UI Development (Web & Mobile)",             0.5,  1.0,  2.5,  ["Shipment Tracking Module Development",  # Month 6-7
                                                                      "Driver-Delegation Module Development"]),
    ("Integration with Existing Software",        0.5,  1.0,  2.0,  ["UI Development (Web & Mobile)",         # Month 7-8
                                                                      "Delivery Confirmation & Alerts Module"]),
    ("System & Integration Testing",              1.0,  2.0,  3.5,  ["Integration with Existing Software"]),  # Month 8-10
    ("Pilot & User Acceptance Testing",           0.5,  1.0,  2.0,  ["System & Integration Testing"]),       # Month 10-11
    ("Deployment & Project Closure",              0.5,  1.0,  1.5,  ["Pilot & User Acceptance Testing"]),     # Month 11-12
]

BUDGET_LIMIT = 200_000
SCHEDULE_LIMIT = 12  # months

# Monthly burn rate estimates (optimistic, most likely, pessimistic)
MONTHLY_BURN = (12_000, 16_000, 22_000)


def pert_sample(optimistic, most_likely, pessimistic):
    """Sample from a PERT-Beta distribution using the standard 4-weight formula."""
    mean = (optimistic + 4 * most_likely + pessimistic) / 6
    # Standard deviation approximation
    sd = (pessimistic - optimistic) / 6
    if sd == 0:
        return mean
    # Shape parameters for the beta distribution
    alpha = ((mean - optimistic) / (pessimistic - optimistic)) * \
            ((mean - optimistic) * (pessimistic - mean) / (sd ** 2) - 1)
    beta_param = alpha * (pessimistic - mean) / (mean - optimistic)
    if alpha <= 0 or beta_param <= 0:
        return mean
    sample = random.betavariate(alpha, beta_param)
    return optimistic + sample * (pessimistic - optimistic)


def simulate_once():
    """Run one simulation pass. Returns (total_duration, total_cost, task_finish_times)."""
    finish_times = {}

    for name, opt, ml, pess, predecessors in tasks:
        duration = pert_sample(opt, ml, pess)
        if predecessors:
            start = max(finish_times[p] for p in predecessors)
        else:
            start = 0.0
        finish_times[name] = start + duration

    total_duration = max(finish_times.values())

    burn = pert_sample(*MONTHLY_BURN)
    total_cost = total_duration * burn

    return total_duration, total_cost, finish_times


def run_simulation():
    durations = []
    costs = []
    task_finish_all = {name: [] for name, *_ in tasks}
    on_time_count = 0
    on_budget_count = 0
    both_count = 0

    for _ in range(NUM_SIMULATIONS):
        dur, cost, finish_times = simulate_once()
        durations.append(dur)
        costs.append(cost)
        for name in finish_times:
            task_finish_all[name].append(finish_times[name])
        if dur <= SCHEDULE_LIMIT:
            on_time_count += 1
        if cost <= BUDGET_LIMIT:
            on_budget_count += 1
        if dur <= SCHEDULE_LIMIT and cost <= BUDGET_LIMIT:
            both_count += 1

    durations.sort()
    costs.sort()

    print("=" * 70)
    print(f"  MONTE CARLO RISK SIMULATION — {NUM_SIMULATIONS:,} iterations")
    print(f"  Shipping Processing System (Phase 1 schedule)")
    print("=" * 70)

    print("\n--- SCHEDULE RESULTS ---")
    print(f"  Min duration:          {min(durations):.2f} months")
    print(f"  Max duration:          {max(durations):.2f} months")
    print(f"  Mean duration:         {statistics.mean(durations):.2f} months")
    print(f"  Median duration:       {statistics.median(durations):.2f} months")
    print(f"  Std deviation:         {statistics.stdev(durations):.2f} months")
    print(f"  P50 (50th percentile): {durations[len(durations)//2]:.2f} months")
    print(f"  P75 (75th percentile): {durations[int(len(durations)*0.75)]:.2f} months")
    print(f"  P90 (90th percentile): {durations[int(len(durations)*0.90)]:.2f} months")
    print(f"  P95 (95th percentile): {durations[int(len(durations)*0.95)]:.2f} months")

    print(f"\n  Probability of completing within {SCHEDULE_LIMIT} months: "
          f"{on_time_count/NUM_SIMULATIONS*100:.1f}%")

    print("\n--- BUDGET RESULTS ---")
    print(f"  Min cost:              ${min(costs):,.0f}")
    print(f"  Max cost:              ${max(costs):,.0f}")
    print(f"  Mean cost:             ${statistics.mean(costs):,.0f}")
    print(f"  P50:                   ${costs[len(costs)//2]:,.0f}")
    print(f"  P75:                   ${costs[int(len(costs)*0.75)]:,.0f}")
    print(f"  P90:                   ${costs[int(len(costs)*0.90)]:,.0f}")

    print(f"\n  Probability of staying within ${BUDGET_LIMIT:,} budget: "
          f"{on_budget_count/NUM_SIMULATIONS*100:.1f}%")
    print(f"  Probability of BOTH on-time AND on-budget: "
          f"{both_count/NUM_SIMULATIONS*100:.1f}%")

    print("\n--- TASK-LEVEL FINISH TIMES (mean months from start) ---")
    print(f"  {'Task':<45} {'Mean':>6} {'P90':>6}")
    print(f"  {'-'*45} {'-----':>6} {'-----':>6}")
    for name, *_ in tasks:
        vals = sorted(task_finish_all[name])
        mean_val = statistics.mean(vals)
        p90_val = vals[int(len(vals) * 0.90)]
        print(f"  {name:<45} {mean_val:>5.1f}  {p90_val:>5.1f}")

    # Criticality index: how often each task is on the critical path
    print("\n--- CRITICALITY INDEX ---")
    # Re-run to find critical path membership
    crit_count = {name: 0 for name, *_ in tasks}
    random.seed(42)
    for _ in range(NUM_SIMULATIONS):
        finish_times = {}
        task_durations = {}
        for name, opt, ml, pess, predecessors in tasks:
            duration = pert_sample(opt, ml, pess)
            task_durations[name] = duration
            if predecessors:
                start = max(finish_times[p] for p in predecessors)
            else:
                start = 0.0
            finish_times[name] = start + duration

        project_end = max(finish_times.values())
        # Backward pass to find slack
        latest_finish = {name: project_end for name, *_ in tasks}
        for name, opt, ml, pess, predecessors in reversed(tasks):
            for pname, _, _, _, ppreds in tasks:
                if name in ppreds:
                    latest_finish[name] = min(latest_finish[name],
                                              latest_finish[pname] - task_durations[pname])
        for name, *_ in tasks:
            slack = latest_finish[name] - finish_times[name]
            if abs(slack) < 0.001:
                crit_count[name] += 1

    print(f"  {'Task':<45} {'Critical %':>10}")
    print(f"  {'-'*45} {'-'*10}")
    for name, *_ in tasks:
        pct = crit_count[name] / NUM_SIMULATIONS * 100
        print(f"  {name:<45} {pct:>9.1f}%")

    # Write raw data to CSV for charting
    out_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(out_dir, "simulation_results.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["iteration", "duration_months", "cost_dollars"])
        random.seed(42)
        for i in range(NUM_SIMULATIONS):
            dur, cost, _ = simulate_once()
            writer.writerow([i + 1, round(dur, 4), round(cost, 2)])
    print(f"\n  Raw data written to {csv_path}")


if __name__ == "__main__":
    run_simulation()
