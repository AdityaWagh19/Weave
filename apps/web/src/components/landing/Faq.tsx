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
    question: "Is WEAVE just a text generator?",
    answer: (
      <>
        No. Reading the brief is only the first step. WEAVE turns it into a design spec, writes a
        .weave source file, builds the 2D pattern, checks it against explicit rules, drafts the
        threading, tie-up and treadling, simulates every pick, and prepares the cloth preview and
        exports. Each step leaves something you can inspect.
      </>
    ),
  },
  {
    id: "llm",
    question: "Does it need AI or an internet connection?",
    answer: (
      <>
        No. WEAVE reads briefs with fixed rules on your own computer: same brief, same rules, same
        result. Nothing is sent to an external service.
      </>
    ),
  },
  {
    id: "ambiguity",
    question: "What if a brief is vague or asks for something unsupported?",
    answer: (
      <>
        WEAVE stops instead of guessing. A vague brief like “Make me something nice.” gets a
        concrete question back, with a list of structures to choose from. A request for something
        outside the supported list, such as waffle weave, is declined with a list of what is
        supported: plain weave, twill, basket, satin, diamond and herringbone variants. Nothing is
        quietly made up or swapped in.
      </>
    ),
  },
  {
    id: "exports",
    question: "What can I export?",
    answer: (
      <>
        A finished run can be saved as <code>.weave</code> source, a JSON record with the design
        and its files, an SVG cloth preview or a PNG image.
      </>
    ),
  },
  {
    id: "loom",
    question: "Does WEAVE control a physical loom?",
    answer: (
      <>
        No. It produces a draft (threading, tie-up, treadling and lift plan) and simulates the
        picks in software. The 3D loom is a simplified view you can orbit, zoom and replay, not a
        hardware controller or a claim of physical accuracy.
      </>
    ),
  },
  {
    id: "data",
    question: "Where does my data go?",
    answer: (
      <>
        Designs and files stay on your computer. There are no accounts, and no third-party
        services are called.
      </>
    ),
  },
  {
    id: "deferred",
    question: "What is not done yet?",
    answer: (
      <>
        A few things are still open for this release. The design has not had formal human
        acceptance testing or expert weaving review. The 3D loom is a simplified view. Editing the
        draft interactively is not supported yet.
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
            Questions, answered plainly.
          </h2>
          <p className="faq-section__lede">
            What WEAVE does, what it does not do, and where the limits are today.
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
