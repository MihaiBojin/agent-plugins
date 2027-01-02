/*
 * Copyright (c) 2026 Mihai Bojin
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
 */

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { main } from "../plugins/docket/skills/docket/docket.mjs";

/**
 * The docket helper is the deterministic half of a promise: numbers are never
 * reused, a frozen body never changes, and the recorded hash stays checkable
 * forever. Every test here is about a way that promise could quietly break -
 * two writers allocating the same number, a "small fix" landing in a frozen
 * body, a hash that no longer names the text it was recorded against.
 */

/** sha256 of "hello world\n", the classic. */
const HELLO_SHA =
  "a948904f2f0f479b8f8197694b30184b0d2ed1c1cd2a1ec0fb85d299a192a447";

function temporary() {
  return fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "docket-")));
}

function collection(root, name = "rfc", backend = "git") {
  const directory = path.join(root, name);
  fs.mkdirSync(directory, { recursive: true });
  fs.writeFileSync(
    path.join(directory, "docket.toml"),
    `profile = "rfc"\nbackend = "${backend}"\nwidth = 4\n`,
  );
  return directory;
}

/** Runs the helper's CLI in-process, capturing what it said. */
function run(argv, options = {}) {
  let stdout = "";
  let stderr = "";
  const status = main(argv, {
    ...options,
    stdout: { write: (text) => (stdout += text) },
    stderr: { write: (text) => (stderr += text) },
  });
  return { status, stdout, stderr };
}

function git(cwd, args) {
  const result = spawnSync(
    "git",
    ["-c", "user.email=docket@test", "-c", "user.name=docket", ...args],
    { cwd, encoding: "utf8" },
  );
  expect(result.status).toBe(0);
  return result.stdout.trim();
}

/** A collection inside a git repo, with one frozen document committed. */
function frozenArchive() {
  const root = temporary();
  git(root, ["init", "--quiet"]);
  const directory = collection(root, "rfc");
  fs.writeFileSync(path.join(root, "body.md"), "hello world\n");

  const froze = run([
    "freeze",
    directory,
    "1",
    "--title",
    "The first document",
    "--created",
    "2026-08-12",
    "--frozen",
    "2026-08-20",
    "--backend",
    "git",
    "--body",
    path.join(root, "body.md"),
  ]);
  expect(froze.status).toBe(0);
  fs.rmSync(path.join(root, "body.md"));

  git(root, ["add", "."]);
  git(root, ["commit", "--quiet", "-m", "freeze rfc 0001"]);
  return {
    root,
    file: path.join(directory, "0001.md"),
    base: git(root, ["rev-parse", "HEAD"]),
  };
}

/** A repo whose collection is committed, so reserve has a commit to build on. */
function archiveRepo(root, cloneOf) {
  if (cloneOf) {
    git(path.dirname(root), ["clone", "--quiet", cloneOf, root]);
  } else {
    git(root, ["init", "--quiet"]);
  }
  git(root, ["config", "user.email", "docket@test"]);
  git(root, ["config", "user.name", "docket"]);
  if (!cloneOf) {
    collection(root, "rfc");
    git(root, ["add", "."]);
    git(root, ["commit", "--quiet", "-m", "scaffold rfc"]);
  }
  return path.join(root, "rfc");
}

describe("reserve", () => {
  test("is one past the highest file or tag, and gaps stay gaps", () => {
    const root = temporary();
    const directory = archiveRepo(root);
    for (const name of ["0001.md", "0002.md", "0004.md"]) {
      fs.writeFileSync(path.join(directory, name), "x\n");
    }
    // A withdrawn draft keeps its tag, so its number stays burned.
    git(root, ["tag", "docket/rfc/0006"]);

    const { status, stdout } = run(["reserve", directory]);
    expect(status).toBe(0);
    expect(stdout.split("\n")[0]).toBe("0007");
    expect(fs.readFileSync(path.join(directory, "0007.md"), "utf8")).toBe(
      "---\nnumber: 7\nstatus: draft\n---\n",
    );
    expect(git(root, ["rev-parse", "docket/rfc/0007^{commit}"])).toBe(
      git(root, ["rev-parse", "HEAD"]),
    );
    expect(git(root, ["status", "--porcelain", "rfc/0007.md"])).toBe("");
  });

  test("the tag carries a message, so git can sign it", () => {
    const root = temporary();
    const directory = archiveRepo(root);

    expect(run(["reserve", directory]).status).toBe(0);
    expect(git(root, ["cat-file", "-t", "refs/tags/docket/rfc/0001"])).toBe(
      "tag",
    );
  });

  test("a tag that git cannot sign is an error, not a taken number", () => {
    const root = temporary();
    const directory = archiveRepo(root);
    git(root, ["config", "tag.gpgsign", "true"]);
    git(root, ["config", "gpg.program", "false"]);
    const before = git(root, ["rev-parse", "HEAD"]);

    const reserved = run(["reserve", directory]);
    expect(reserved.status).toBe(1);
    expect(reserved.stderr).toContain("cannot create the tag docket/rfc/0001");
    expect(git(root, ["rev-parse", "HEAD"])).toBe(before);
    expect(fs.existsSync(path.join(directory, "0001.md"))).toBe(false);
  });

  test("a writer that lost the push race takes the next number", () => {
    const top = temporary();
    const remote = path.join(top, "remote.git");
    git(top, ["init", "--quiet", "--bare", remote]);
    const seed = path.join(top, "seed");
    fs.mkdirSync(seed);
    archiveRepo(seed);
    git(seed, ["push", "--quiet", remote, "HEAD"]);

    const first = archiveRepo(path.join(top, "first"), remote);
    const second = archiveRepo(path.join(top, "second"), remote);
    const before = git(path.join(top, "second"), ["rev-parse", "HEAD"]);

    expect(run(["reserve", first]).stdout.split("\n")[0]).toBe("0001");
    // The second clone has not fetched the first one's tag.
    const raced = run(["reserve", second]);
    expect(raced.status).toBe(0);
    expect(raced.stdout.split("\n")[0]).toBe("0002");

    const secondRoot = path.join(top, "second");
    expect(fs.existsSync(path.join(second, "0001.md"))).toBe(false);
    expect(git(secondRoot, ["rev-parse", "HEAD~1"])).toBe(before);
    expect(git(top, ["--git-dir", remote, "tag", "--list"])).toBe(
      "docket/rfc/0001\ndocket/rfc/0002",
    );
  });

  test("refuses a directory that is not a collection", () => {
    const { status, stderr } = run(["reserve", temporary()]);
    expect(status).toBe(1);
    expect(stderr).toContain("docket.toml");
  });
});

describe("freeze and verify", () => {
  test("round-trips: the recorded hash is the body's, and verify agrees", () => {
    const root = temporary();
    const directory = collection(root);
    fs.writeFileSync(path.join(root, "body.md"), "hello world\n");

    const froze = run([
      "freeze",
      directory,
      "12",
      "--title",
      'A title with "quotes"',
      "--created",
      "2026-08-01",
      "--frozen",
      "2026-08-20",
      "--backend",
      "notion/page/aab35f24c80846f5a0d3311a9d78f21f",
      "--body",
      path.join(root, "body.md"),
    ]);
    expect(froze.status).toBe(0);

    const file = path.join(directory, "0012.md");
    const written = fs.readFileSync(file, "utf8");
    expect(written).toContain(`content_sha256: ${HELLO_SHA}`);
    expect(written).toContain("status: frozen");
    expect(written.endsWith("---\n\nhello world\n")).toBe(true);

    expect(run(["verify", file]).status).toBe(0);

    // A changed body is exactly what verify exists to catch.
    fs.writeFileSync(file, written.replace("hello world", "hello there"));
    const changed = run(["verify", file]);
    expect(changed.status).toBe(1);
    expect(changed.stderr).toContain("does not match");
  });

  test("replaces the reserved stub of the same number", () => {
    const root = temporary();
    const directory = collection(root);
    fs.writeFileSync(
      path.join(directory, "0003.md"),
      "---\nnumber: 3\nstatus: draft\n---\n",
    );
    fs.writeFileSync(path.join(root, "body.md"), "hello world\n");

    const froze = run([
      "freeze",
      directory,
      "3",
      "--title",
      "Reserved first",
      "--created",
      "2026-08-01",
      "--backend",
      "git",
      "--body",
      path.join(root, "body.md"),
    ]);
    expect(froze.status).toBe(0);
    expect(fs.readFileSync(path.join(directory, "0003.md"), "utf8")).toContain(
      `content_sha256: ${HELLO_SHA}`,
    );
  });

  test("never overwrites an existing number", () => {
    const root = temporary();
    const directory = collection(root);
    fs.writeFileSync(path.join(directory, "0007.md"), "taken\n");
    fs.writeFileSync(path.join(root, "body.md"), "hello world\n");

    const { status, stderr } = run([
      "freeze",
      directory,
      "7",
      "--title",
      "A collision",
      "--created",
      "2026-08-01",
      "--backend",
      "git",
      "--body",
      path.join(root, "body.md"),
    ]);
    expect(status).toBe(1);
    expect(stderr).toContain("never reused");
    expect(fs.readFileSync(path.join(directory, "0007.md"), "utf8")).toBe(
      "taken\n",
    );
  });
});

describe("set", () => {
  test("refuses every key that is not status, superseded_by or errata", () => {
    const { file } = frozenArchive();
    const before = fs.readFileSync(file, "utf8");

    for (const [key, value] of [
      ["title", "A better title"],
      ["content_sha256", "0".repeat(64)],
      ["number", "2"],
      ["created", "2026-01-01"],
    ]) {
      const { status, stderr } = run(["set", file, key, value]);
      expect(status).toBe(2);
      expect(stderr).toContain(key);
    }
    // Refused means untouched, byte for byte.
    expect(fs.readFileSync(file, "utf8")).toBe(before);
  });

  test("writes the three keys it allows, and only their lines", () => {
    const { file } = frozenArchive();

    expect(run(["set", file, "superseded_by", "2"]).status).toBe(0);
    expect(run(["set", file, "status", "superseded"]).status).toBe(0);
    expect(
      run([
        "set",
        file,
        "errata",
        "section 2 misnames the table",
        "--date",
        "2026-08-21",
      ]).status,
    ).toBe(0);

    const text = fs.readFileSync(file, "utf8");
    expect(text).toContain("superseded_by: 2");
    expect(text).toContain("status: superseded");
    expect(text).toContain('- "2026-08-21: section 2 misnames the table"');
    // The body and its hash are untouched by all three.
    expect(text.endsWith("---\n\nhello world\n")).toBe(true);
    expect(run(["verify", file]).status).toBe(0);
  });

  test("refuses a status outside the stage set", () => {
    const { file } = frozenArchive();
    const { status, stderr } = run(["set", file, "status", "finished"]);
    expect(status).toBe(2);
    expect(stderr).toContain("not a status");
  });

  test("refuses a status that would thaw a frozen file", () => {
    const { file } = frozenArchive();
    const before = fs.readFileSync(file, "utf8");
    const { status, stderr } = run(["set", file, "status", "draft"]);
    expect(status).toBe(2);
    expect(stderr).toContain("never back to 'draft'");
    expect(fs.readFileSync(file, "utf8")).toBe(before);

    expect(run(["set", file, "status", "superseded"]).status).toBe(0);
  });
});

describe("ci-check", () => {
  test("accepts a supersession: superseded_by, status and an erratum", () => {
    const { root, file, base } = frozenArchive();
    run(["set", file, "superseded_by", "2"]);
    run(["set", file, "status", "superseded"]);
    run(["set", file, "errata", "superseded in full", "--date", "2026-08-22"]);

    const { status, stdout } = run(["ci-check", base], { dir: root });
    expect(status).toBe(0);
    expect(stdout).toContain("within the rule");
  });

  test("rejects a body edit to a frozen file", () => {
    const { root, file, base } = frozenArchive();
    fs.writeFileSync(
      file,
      fs
        .readFileSync(file, "utf8")
        .replace("hello world", "hello world, but improved"),
    );

    const { status, stderr } = run(["ci-check", base], { dir: root });
    expect(status).toBe(1);
    expect(stderr).toContain("the body may not change");
  });

  test("rejects an immutable frontmatter edit and a thawing status", () => {
    const { root, file, base } = frozenArchive();
    fs.writeFileSync(
      file,
      fs
        .readFileSync(file, "utf8")
        .replace('title: "The first document"', 'title: "A quiet rename"')
        .replace("status: frozen", "status: draft"),
    );

    const { status, stderr } = run(["ci-check", base], { dir: root });
    expect(status).toBe(1);
    expect(stderr).toContain("'title' may not change");
    expect(stderr).toContain("never back to 'draft'");
  });

  test("leaves new documents and untouched files alone", () => {
    const { root, base } = frozenArchive();
    fs.writeFileSync(path.join(root, "rfc", "0002.md"), "a new draft\n");
    git(root, ["add", "rfc/0002.md"]);

    const { status, stdout } = run(["ci-check", base], { dir: root });
    expect(status).toBe(0);
    expect(stdout).toContain("No frozen document was touched");
  });
});
