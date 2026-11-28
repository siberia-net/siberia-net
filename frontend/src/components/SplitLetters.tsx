import { memo } from "react";

type Props = {
  text: string;
  className?: string;
};

export const SplitLetters = memo(function SplitLetters({ text, className }: Props) {
  return (
    <span className={className} aria-hidden="true">
      {Array.from(text).map((letter, index) => (
        <span className="letter" key={`${letter}-${index}`}>
          {letter === " " ? "\u00a0" : letter}
        </span>
      ))}
    </span>
  );
});
