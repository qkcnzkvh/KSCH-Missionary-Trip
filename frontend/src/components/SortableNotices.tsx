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
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable } from "@dnd-kit/sortable";
import { GripIcon } from "@/components/Icons";
import { Card } from "@/components/ui";
import type { NoticeSummary } from "@/lib/notices";

// 관리자 전용: 목록에서 손잡이(≡)를 바로 끌어 순서를 바꿉니다. (별도 '순서 변경' 모드 없음)
// 끄는 동안 항목이 따라다니거나 자리가 미리 바뀌는 미리보기는 보여주지 않고, 놓으면 그 자리로 이동합니다.
// 끌고 있는 항목과 놓을 위치만 옅은 배경으로 표시합니다. 터치·마우스·키보드(손잡이에 포커스 후 Space, 방향키)로 모두 가능합니다.
export default function SortableNotices({
  items,
  onReorder,
  renderRow,
}: {
  items: NoticeSummary[];
  onReorder: (next: NoticeSummary[]) => void;
  renderRow: (n: NoticeSummary) => React.ReactNode;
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
      {/* strategy 가 아무 이동도 만들지 않으므로 목록은 놓는 순간에만 바뀝니다 */}
      <SortableContext items={items.map((n) => n.id)} strategy={() => null}>
        <Card className="mt-5 divide-y divide-sand/30 py-1">
          {items.map((n) => (
            <Row key={n.id} n={n} renderRow={renderRow} />
          ))}
        </Card>
      </SortableContext>
    </DndContext>
  );
}

function Row({ n, renderRow }: { n: NoticeSummary; renderRow: (n: NoticeSummary) => React.ReactNode }) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, isDragging, isOver } = useSortable({ id: n.id });
  return (
    <div
      ref={setNodeRef}
      className={`flex items-center gap-1 ${isDragging ? "bg-cream" : isOver ? "bg-cream/60" : ""}`}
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
      <div className="min-w-0 flex-1">{renderRow(n)}</div>
    </div>
  );
}
