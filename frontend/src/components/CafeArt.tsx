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

export function EmptyTable() {
  return (
    <div className="empty-table" aria-hidden="true">
      <InkPerson />
      <Tabletop />
      <InkPerson />
    </div>
  );
}
