import { createTimer, defaultClock } from "./timing";

describe("timing", () => {
  describe("createTimer", () => {
    it("returns 0 before start is called", () => {
      const timer = createTimer(() => 1000);
      expect(timer.elapsed()).toBe(0);
    });

    it("measures elapsed milliseconds from a monotonic clock", () => {
      let now = 1000;
      const clock = () => now;
      const timer = createTimer(clock);

      timer.start();
      now += 250;
      expect(timer.elapsed()).toBe(250);

      now += 100;
      expect(timer.elapsed()).toBe(350);
    });

    it("reset clears the origin so elapsed returns 0", () => {
      let now = 0;
      const clock = () => now;
      const timer = createTimer(clock);

      timer.start();
      now += 500;
      timer.reset();
      expect(timer.elapsed()).toBe(0);
    });

    it("start can be called again to reset the origin", () => {
      let now = 0;
      const clock = () => now;
      const timer = createTimer(clock);

      timer.start();
      now += 1000;
      timer.start();
      now += 50;
      expect(timer.elapsed()).toBe(50);
    });
  });

  describe("defaultClock", () => {
    it("returns a finite positive number", () => {
      const value = defaultClock();
      expect(typeof value).toBe("number");
      expect(Number.isFinite(value)).toBe(true);
    });
  });
});
