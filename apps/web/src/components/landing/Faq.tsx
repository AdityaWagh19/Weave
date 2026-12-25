import * as Accordion from "@radix-ui/react-accordion";
import { Plus } from "lucide-react";
import type { ReactNode } from "react";

interface FaqItem {
  id: string;
  question: string;
  answer: ReactNode;
}

const FAQ_ITEMS: FaqItem[] = [
  {
    id: "parser",
    question: "Is WEAVE just a prompt parser?",
    answer: (
      <>
        No. Interpretation is only the first step. WEAVE turns the brief into a structured
        DesignSpec, emits a canonical .weave DSL file, compiles it into a hash-linked
        representation, generates the interlacement matrix, validates it against explicit rules,
        drafts the threading, tie-up and treadling, simulates every pick and prepares exports. Each
        stage leaves its own inspectable artifact.
      </>
    ),
  },
  {
    id: "llm",
    question: "Does it need an LLM or an API key?",
    answer: (
      <>
        No. On the current local release candidate, the deterministic baseline interpreter is
        authoritative — same brief, same rules, same result. No model, API key or external service
        is called. A small-language-model path exists only as a diagnostic and is not selected for
        the live pipeline.
      </>
    ),
  },
  {
    id: "ambiguity",
    question: "What happens when a brief is ambiguous or unsupported?",
    answer: (
      <>
        WEAVE stops instead of guessing. A vague brief like “Make me something nice.” returns a
        concrete clarification question with candidate structures. A request outside the frozen
        registry — waffle weave, for example — returns an unsupported result that lists the
        families that are supported. Nothing is silently invented or substituted.
      </>
    ),
  },
  {
    id: "exports",
    question: "What can I export?",
    answer: (
      <>
        Every successful run can be taken away as <code>.weave</code> source, a JSON bundle with
        the spec and artifacts, an SVG rendering and a PNG preview. Frozen samples export in the
        browser from the bundled run; the live studio exports from the local API.
      </>
    ),
  },
  {
    id: "loom",
    question: "Does WEAVE control a physical loom?",
    answer: (
      <>
        No. It produces a draft — threading, tie-up, treadling and lift plan — and runs a software
        simulation of the picks. The 3D loom is a simplified visualization of the reported state,
        not a physical-accuracy claim and not a hardware controller.
      </>
    ),
  },
  {
    id: "data",
    question: "Where does my data go?",
    answer: (
      <>
        Nowhere unless you send it. The live studio talks to the WEAVE API running on your own
        machine and stores designs in local SQLite and artifact files. Samples are bundled frozen
        files. There are no accounts and no third-party services are called.
      </>
    ),
  },
  {
    id: "deferred",
    question: "What is still deferred?",
    answer: (
      <>
        Honest limits for this release: A1 human acceptance has not been claimed, domain review
        remains provisional, the small-language-model path is diagnostic only, the 3D loom is a
        simplified visualization, and the Postgres/Docker runtime has not been exercised locally.
        Interactive draft editing is out of scope for this release.
      </>
    ),
  },
];

export function Faq() {
  return (
    <section className="faq-section" aria-labelledby="faq-title">
      <div className="container">
        <header className="faq-section__head" data-reveal>
          <p className="eyebrow">Plain answers</p>
          <h2 id="faq-title" className="faq-section__title">
            A few honest questions.
          </h2>
          <p className="faq-section__lede">
            What WEAVE does, what it deliberately does not do, and where the limits are right now.
          </p>
        </header>

        <Accordion.Root type="single" collapsible className="faq" data-reveal>
          {FAQ_ITEMS.map((item) => (
            <Accordion.Item key={item.id} value={item.id} className="faq__item">
              <Accordion.Header className="faq__header">
                <Accordion.Trigger className="faq__trigger">
                  <span>{item.question}</span>
                  <Plus className="faq__icon" size={18} aria-hidden="true" />
                </Accordion.Trigger>
              </Accordion.Header>
              <Accordion.Content className="faq__content">
                <div className="faq__answer">{item.answer}</div>
              </Accordion.Content>
            </Accordion.Item>
          ))}
        </Accordion.Root>
      </div>
    </section>
  );
}
