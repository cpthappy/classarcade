"use client";

import type { RendererProps } from "@/lib/renderers";

import { AnagramQuestion } from "./questions/anagram-question";
import { ClozeQuestion } from "./questions/cloze-question";
import { HotspotQuestion } from "./questions/hotspot-question";
import { MultiSelectQuestion } from "./questions/multi-select-question";
import { NumericQuestion } from "./questions/numeric-question";
import { OrderingQuestion } from "./questions/ordering-question";
import { ShortAnswerQuestion } from "./questions/short-answer-question";
import { SingleChoiceQuestion } from "./questions/single-choice-question";
import { TrueFalseQuestion } from "./questions/true-false-question";

export function QuizRaceRenderer(props: RendererProps) {
  switch (props.question.type) {
    case "multi_select":
      return <MultiSelectQuestion {...props} />;
    case "true_false":
      return <TrueFalseQuestion {...props} />;
    case "cloze":
      return <ClozeQuestion {...props} />;
    case "ordering":
      return <OrderingQuestion {...props} />;
    case "anagram":
      return <AnagramQuestion {...props} />;
    case "short_answer":
      return <ShortAnswerQuestion {...props} />;
    case "numeric":
      return <NumericQuestion {...props} />;
    case "hotspot":
      return <HotspotQuestion {...props} />;
    case "single_choice":
    default:
      return <SingleChoiceQuestion {...props} />;
  }
}
