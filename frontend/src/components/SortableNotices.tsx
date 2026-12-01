"use client";

import {
  closestCenter,
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripIcon, PinIcon } from "@/components/Icons";
import { Card } from "@/components/ui";
import type { NoticeSummary } from "@/lib/notices";

// 관리자 전용: 손잡이를 끌어서 공지 순서를 바꿉니다. 터치(휴대폰)·마우스·키보드(손잡이에 포커스 후 Space, 방향키)로 모두 가능합니다.
export default function SortableNotices({
  items,
  onReorder,
}: {
  items: NoticeSummary[];
  onReorder: (next: NoticeSummary[]) => void;
}) {
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  function onDragEnd(e: DragEndEvent) {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const from = items.findIndex((n) => n.id === active.id);
    const to = items.findIndex((n) => n.id === over.id);
    if (from < 0 || to < 0) return;
    onReorder(arrayMove(items, from, to));
  }

  return (
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
      <SortableContext items={items.map((n) => n.id)} strategy={verticalListSortingStrategy}>
        <Card className="mt-3 divide-y divide-sand/30 py-1">
          {items.map((n) => (
            <Row key={n.id} n={n} />
          ))}
        </Card>
      </SortableContext>
    </DndContext>
  );
}

function Row({ n }: { n: NoticeSummary }) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({ id: n.id });
  return (
    <div
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`flex min-h-14 items-center gap-3 bg-white px-3 ${isDragging ? "relative z-10 rounded-2xl shadow-card" : ""}`}
    >
      <button
        type="button"
        ref={setActivatorNodeRef}
        {...attributes}
        {...listeners}
        aria-label={`${n.title} 순서 이동`}
        style={{ touchAction: "none" }}
        className="flex h-11 w-11 shrink-0 cursor-grab items-center justify-center rounded-full text-taupe active:cursor-grabbing"
      >
        <GripIcon className="h-5 w-5" />
      </button>
      <div className="min-w-0 flex-1 py-2">
        <div className="flex items-center gap-1.5 text-base font-semibold">
          {n.is_pinned && <PinIcon className="h-4 w-4 shrink-0 text-rose" />}
          <span className="truncate">{n.title}</span>
        </div>
        {n.is_pinned && <div className="text-sm text-taupe">고정</div>}
      </div>
    </div>
  );
}
