import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { TrialRecord } from "../../task-runtime/types";
import BodyScanTask from "./BodyScanTask.vue";

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
});

describe("BodyScanTask", () => {
  it("stays in preparation until the user explicitly starts", async () => {
    vi.useFakeTimers();
    const wrapper = mount(BodyScanTask, {
      props: { config: { partsCount: 3, secondsPerPart: 2, scanRounds: 1 } },
    });

    expect(wrapper.find('[data-testid="scan-instruction"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="scan-scanning"]').exists()).toBe(false);
    expect(vi.getTimerCount()).toBe(0);

    await vi.advanceTimersByTimeAsync(30_000);
    expect(wrapper.find('[data-testid="scan-instruction"]').exists()).toBe(true);
    expect(wrapper.emitted("complete")).toBeUndefined();
    wrapper.unmount();
  });

  it("advances through every body part and round before reflection completes normally", async () => {
    vi.useFakeTimers();
    const wrapper = mount(BodyScanTask, {
      props: { config: { partsCount: 3, secondsPerPart: 2, scanRounds: 2 } },
    });

    await wrapper.find('[data-testid="scan-start"]').trigger("click");
    expect(wrapper.find('[data-testid="scan-scanning"]').text()).toContain("脚趾");

    await vi.advanceTimersByTimeAsync(2_000);
    expect(wrapper.find('[data-testid="scan-scanning"]').text()).toContain("脚掌");
    await vi.advanceTimersByTimeAsync(2_000);
    expect(wrapper.find('[data-testid="scan-scanning"]').text()).toContain("脚踝");
    await vi.advanceTimersByTimeAsync(2_000);
    expect(wrapper.find('[data-testid="scan-progress"]').text()).toContain("2 / 2");
    expect(wrapper.find('[data-testid="scan-scanning"]').text()).toContain("脚趾");

    await vi.advanceTimersByTimeAsync(6_000);
    expect(wrapper.find('[data-testid="scan-reflection"]').exists()).toBe(true);
    expect(wrapper.emitted("complete")).toBeUndefined();

    await wrapper.find('[data-testid="scan-complete"]').trigger("click");
    const emittedTrials = (wrapper.emitted<TrialRecord[]>("trial") ?? []).map((event) => event[0]);
    expect(emittedTrials).toHaveLength(1);
    expect(emittedTrials[0]!.stimulus).toMatchObject({
      bodyPartsScanned: 3,
      scansCompleted: 2,
    });
    expect(wrapper.emitted<TrialRecord[][]>("complete")![0]![0]).toEqual(emittedTrials);
    expect(wrapper.find('[data-testid="scan-complete"]').exists()).toBe(false);
    wrapper.unmount();
  });

  it("clears the active body-part timer when unmounted", async () => {
    vi.useFakeTimers();
    const wrapper = mount(BodyScanTask, {
      props: { config: { partsCount: 3, secondsPerPart: 2, scanRounds: 1 } },
    });

    await wrapper.find('[data-testid="scan-start"]').trigger("click");
    expect(vi.getTimerCount()).toBe(1);
    wrapper.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("emits skip without completing when the user pauses and returns", async () => {
    const wrapper = mount(BodyScanTask, {
      props: { config: { partsCount: 3, secondsPerPart: 2, scanRounds: 1 } },
    });

    await wrapper.find('[data-testid="scan-end-early"]').trigger("click");

    expect(wrapper.emitted("skip")).toHaveLength(1);
    expect(wrapper.emitted("complete")).toBeUndefined();
    expect(wrapper.find('[data-testid="scan-end-early"]').exists()).toBe(false);
    wrapper.unmount();
  });
});
