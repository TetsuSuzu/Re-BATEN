# Input Prompt (Battle Pencil Revival MVP)

> The original request that the draft was based on. Kept as-is as the premise for the design documents and architecture diagram.

---

I want to build a web game that revives "Battle Pencil" (Batoen), which was popular mainly among elementary school children in Japan in the early Heisei era (around 1990), using modern technology such as generative AI.

First, please build a prototype that I can actually play with. There is no need to define detailed specifications from the start. Implement it until it works as a game, then we will improve it while playing it.

# Game Concept

Keep the simple fun of the original Batoen, "roll a pencil and fight your opponent with the move on the face that lands up", and evolve it into a modern kind of play by using generative AI.

Do not simply recreate the original Batoen look. Aim for an experience that combines a retro pencil with a modern digital game.

# Game Experience to Achieve First

The rough flow is as follows.

1. The player enters a theme they like.
   Examples: "the school principal", "a cat that controls fire", "an AWS engineer"

2. The AI generates a character and a Batoen from the theme.
   - Character
   - HP
   - Moves and effects for the 6 faces of the pencil

3. The player reviews the generated Batoen.

4. If the player dislikes a move, they can have the AI modify it with natural language such as
   "make it look stronger" or
   "make it a funnier move".

5. The player battles the CPU with the finished Batoen.

6. When the player "rolls the pencil", one face is chosen at random,
   and its move causes an attack, a heal, a miss, and so on.

7. The two sides fight in turns until someone's HP runs out, and the winner is decided.

# UI Direction

- For PC browsers
- A large 3D hexagonal pencil as the star of the game
- Make the moment of rolling the pencil and the moment a move activates fun
- A modern game UI based on dark + neon
- Display character images as well
- A design that lets players feel the gap between the old play style and modern technology

For the detailed screen layout, button placement, effects, and animations, propose and implement whatever fits this concept.

# What to Do This Time

Do not aim for a finished product.
Build "create a Batoen and play one match against the CPU" as the first MVP.

For move balance, effects, UI, and the AI generation method, first propose and implement something reasonable.

After that, we will improve it together while looking at how it actually runs.
