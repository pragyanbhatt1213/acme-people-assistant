interface UserBubbleProps {
  text: string;
}

export function UserBubble({ text }: UserBubbleProps) {
  return (
    <div className="flex justify-end">
      <div className="bg-subtle text-ink rounded-2xl px-4 py-2.5 max-w-[85%] text-sm sm:text-[15px] leading-relaxed whitespace-pre-wrap break-words">
        {text}
      </div>
    </div>
  );
}
