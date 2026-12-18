function schedule(rows, day, hall) {
  return rows
    .filter(
      (s) =>
        s.status === "live" &&
        (!day || s.day === day) &&
        (!hall || s.hall === hall),
    )
    .sort((a, b) => a.day.localeCompare(b.day) || a.start - b.start);
}

function schedulePage(rows, day, hall) {
  return controls() + listing(schedule(rows, day, hall));
}
