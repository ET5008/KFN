import type { CSSProperties } from "react";
import type { PersonRef } from "../api";

const ASSETS = "/assets/cafe";

/** Original vector artwork exported from the selected Café concept in Figma. */
export function InkPerson({ className = "" }: { className?: string }) {
  return (
    <span className={`ink-person ${className}`} aria-hidden="true">
      <img src={`${ASSETS}/person.svg`} alt="" />
    </span>
  );
}

export function Tabletop({ index = 0 }: { index?: number }) {
  return (
    <img
      className="tabletop"
      src={`${ASSETS}/table-${String((index % 5) + 1).padStart(2, "0")}.svg`}
      alt=""
      aria-hidden="true"
    />
  );
}

const THREE_SEATS = [
  [14, 78],
  [168, 78],
  [94, 175],
];
const FOUR_SEATS = [
  [14, 78],
  [168, 78],
  [94, 48],
  [94, 175],
];

export function Gathering({
  members,
  index,
}: {
  members: PersonRef[];
  index: number;
}) {
  const seats = members.length === 4 ? FOUR_SEATS : THREE_SEATS;
  const large =
    members.length > 4 || members.some((member) => member.name.length > 10);
  return (
    <div className={`gathering-art${large ? " large-gathering" : ""}`}>
      <span className="gathering-number" aria-hidden="true">
        {String(index + 1).padStart(2, "0")}
      </span>
      <div className="gathering-table">
        <Tabletop index={index} />
      </div>
      <div className="gathering-seats">
        {members.map((member, seat) => (
          <div
            className="gathering-seat"
            key={member.id}
            style={
              !large
                ? ({
                    "--seat-x": `${seats[seat][0]}px`,
                    "--seat-y": `${seats[seat][1]}px`,
                  } as CSSProperties)
                : undefined
            }
          >
            <InkPerson />
            <span className="seat-name">{member.name}</span>
          </div>
        ))}
      </div>
      <span className="gathering-count">{members.length} people</span>
    </div>
  );
}

/** A capacity illustration, driven by the same k as the group-size controls. */
export function TableSizeIllustration({ size }: { size: number }) {
  const seats = Array.from({ length: size }, (_, index) => {
    if (size === 2)
      return [
        [25, 100],
        [215, 100],
      ][index];
    if (size === 3)
      return [
        [25, 100],
        [215, 100],
        [120, 175],
      ][index];
    if (size === 4)
      return [
        [25, 100],
        [215, 100],
        [120, 25],
        [120, 175],
      ][index];
    const angle = -Math.PI / 2 + (2 * Math.PI * index) / size;
    return [120 + 95 * Math.cos(angle), 100 + 75 * Math.sin(angle)];
  });

  return (
    <div
      className="table-size-illustration"
      role="img"
      aria-label={`${size} people at a table`}
    >
      <Tabletop />
      {seats.map(([x, y], index) => (
        <span
          key={index}
          className="table-size-seat"
          style={{ left: x - 15, top: y - 19 }}
        >
          <InkPerson />
        </span>
      ))}
    </div>
  );
}

export function EmptyTable() {
  return (
    <div className="empty-table" aria-hidden="true">
      <InkPerson />
      <Tabletop />
      <InkPerson />
    </div>
  );
}
