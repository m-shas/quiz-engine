"""
Generates proper PDF files from the educational content provided
(the project PDFs appear to be in a non-standard format).
"""

import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

OUT_DIR = os.path.join(os.path.dirname(__file__), "sample_pdfs")
os.makedirs(OUT_DIR, exist_ok=True)

STYLES = getSampleStyleSheet()

CONTENT = {
    "peblo_grade4_english_grammar.pdf": {
        "title": "Peblo Sample Content – Grade 4 English",
        "subtitle": "Topic: Grammar and Vocabulary",
        "body": """
A noun is the name of a person, place, animal, or thing. For example, 'dog', 'school', and 'London' are all nouns.

An adjective is a word that describes a noun. Words like 'quick', 'happy', and 'cold' are adjectives.

A verb is a word that describes an action or state. Words like 'run', 'jump', 'go', and 'fly' are verbs. Verbs describe actions.

Plural nouns refer to more than one person, place, or thing. The plural of 'child' is 'children'. Most nouns add -s or -es to become plural.

Subject-verb agreement: A singular subject takes a singular verb. For example, "She goes to school every day." The verb 'goes' agrees with the singular subject 'she'.

Synonyms are words that have similar meanings. For example, 'happy' and 'joyful' are synonyms. Antonyms are words with opposite meanings. The opposite of 'hot' is 'cold'.

1. (MCQ) Choose the correct plural of 'child'.
A. Childs
B. Children
C. Childes
D. Child
Answer: B. Children

2. (True/False) A noun is the name of a person, place, animal, or thing.
Answer: True

3. (Fill) Fill in the blank: She ____ to school every day.
Answer: goes

4. (MCQ) Which word is an adjective?
A. Quick
B. Run
C. Jump
D. Play
Answer: A. Quick

5. (Fill) Fill in the blank: The opposite of 'hot' is ____.
Answer: cold

6. (True/False) Verbs describe actions.
Answer: True

7. (MCQ) Which sentence is correct?
A. She go to school
B. She goes to school
C. She going school
D. She gone school
Answer: B. She goes to school

8. (Fill) Fill in the blank: Birds can ____ in the sky.
Answer: fly

9. (MCQ) Which word is a synonym of 'happy'?
A. Sad
B. Joyful
C. Angry
D. Tired
Answer: B. Joyful

10. (True/False) An adjective describes a noun.
Answer: True
""",
    },
    "peblo_grade3_science_plants_animals.pdf": {
        "title": "Peblo Sample Content – Grade 3 Science",
        "subtitle": "Topic: Plants and Animals",
        "body": """
Plants are living organisms that make their own food through a process called photosynthesis. Photosynthesis takes place mainly in the leaves. Leaves contain a green substance called chlorophyll that captures sunlight.

Parts of a plant: A plant has several main parts — roots, stem, leaves, and flowers. The roots absorb water and minerals from the soil. The stem carries water and nutrients from the roots to the rest of the plant. Leaves make food for the plant. Flowers are used for reproduction. During photosynthesis, plants release oxygen gas.

Animals can be classified by what they eat. Herbivores are animals that eat only plants. Examples include cows, goats, and deer. Carnivores are animals that eat only meat. Examples include lions and tigers. Omnivores eat both plants and animals.

Birds are animals that can lay eggs. Many animals reproduce by laying eggs, including fish, reptiles, and birds. Fish are animals that live in water.

Unlike plants, animals cannot make their own food. They must eat other organisms to get energy.

1. (MCQ) Which part of a plant makes food?
A. Root
B. Leaf
C. Stem
D. Flower
Answer: B. Leaf

2. (True/False) Plants need sunlight to grow.
Answer: True

3. (Fill) Fill in the blank: Animals that eat only plants are called ____.
Answer: Herbivores

4. (MCQ) Which animal is a carnivore?
A. Cow
B. Lion
C. Goat
D. Deer
Answer: B. Lion

5. (Fill) Fill in the blank: The part of the plant that absorbs water from soil is the ____.
Answer: Root

6. (True/False) Birds are animals that can lay eggs.
Answer: True

7. (MCQ) Which of these is not a plant part?
A. Leaf
B. Root
C. Stem
D. Wing
Answer: D. Wing

8. (Fill) Fill in the blank: Plants release ____ gas during photosynthesis.
Answer: Oxygen

9. (True/False) All animals can make their own food.
Answer: False

10. (MCQ) Which animal lives in water?
A. Tiger
B. Fish
C. Elephant
D. Dog
Answer: B. Fish
""",
    },
    "peblo_grade1_math_numbers.pdf": {
        "title": "Peblo Sample Content – Grade 1 Mathematics",
        "subtitle": "Topic: Numbers, Counting and Shapes",
        "body": """
Numbers are used to count objects. We count 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 and beyond. After 19 comes 20. We can compare numbers: 15 is greater than 12. The smallest of 4, 6, 7, 9 is 4.

Addition means putting numbers together. When we add 7 + 2 we get 9. When we add 5 + 5 we get 10. When we add 10 - 4 we get 6.

Shapes: A triangle has three sides and three corners. A square has four equal sides and four corners. A rectangle has four sides and four corners — opposite sides are equal. A circle is a round shape with no corners.

Counting: We count objects one by one. Numbers help us tell how many there are. Counting in order from smallest to largest helps us understand the number line.

1. (MCQ) How many sides does a triangle have?
A. 2
B. 3
C. 4
D. 5
Answer: B. 3

2. (MCQ) Which number comes after 19?
A. 18
B. 20
C. 21
D. 17
Answer: B. 20

3. (Fill) Fill in the blank: 7 + 2 = ____.
Answer: 9

4. (True/False) A square has four equal sides.
Answer: True

5. (MCQ) Which shape is round?
A. Square
B. Triangle
C. Circle
D. Rectangle
Answer: C. Circle

6. (Fill) Fill in the blank: 10 - 4 = ____.
Answer: 6

7. (True/False) The number 15 is greater than 12.
Answer: True

8. (MCQ) Which number is the smallest?
A. 9
B. 4
C. 7
D. 6
Answer: B. 4

9. (Fill) Fill in the blank: 5 + 5 = ____.
Answer: 10

10. (MCQ) How many corners does a rectangle have?
A. 2
B. 3
C. 4
D. 5
Answer: C. 4
""",
    },
}


def make_pdf(filename: str, data: dict) -> str:
    out_path = os.path.join(OUT_DIR, filename)
    doc = SimpleDocTemplate(out_path, pagesize=letter,
                            rightMargin=inch, leftMargin=inch,
                            topMargin=inch, bottomMargin=inch)
    story = []

    title_style = ParagraphStyle(
        "Title2", parent=STYLES["Title"], fontSize=16, spaceAfter=6
    )
    sub_style = ParagraphStyle(
        "Sub", parent=STYLES["Heading2"], fontSize=13, spaceAfter=12
    )
    body_style = ParagraphStyle(
        "Body", parent=STYLES["Normal"], fontSize=11, leading=16, spaceAfter=8
    )

    story.append(Paragraph(data["title"], title_style))
    story.append(Paragraph(data["subtitle"], sub_style))
    story.append(Spacer(1, 0.2 * inch))

    for line in data["body"].strip().splitlines():
        if line.strip():
            story.append(Paragraph(line.strip(), body_style))

    doc.build(story)
    print(f"  Created: {out_path}")
    return out_path


if __name__ == "__main__":
    print("Generating sample PDFs...")
    for fname, data in CONTENT.items():
        make_pdf(fname, data)
    print("Done.")
