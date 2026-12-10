
const essay = document.getElementById("essay");

essay.addEventListener("input", () => {
    const words = essay.value.match(/[a-zA-Z]+/g) || [];
    document.getElementById("wordCount").innerText =
        "Words: " + words.length;
});


async function checkEssay() {

    const text = essay.value.trim();
    const topic = document.getElementById("topic").value.trim();
    const btn = document.getElementById("checkBtn");

    if ((text.match(/[a-zA-Z]+/g) || []).length < 10) {
        alert("Please enter at least 10 words!");
        return;
    }

    btn.disabled = true;
    btn.innerText = "AI is evaluating...";

    document.getElementById("warning").innerText = "";

    try {

        const response = await fetch("/evaluate", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                essay: text,
                topic: topic
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Evaluation failed");
        }

        document.getElementById("result").classList.remove("hidden");

        document.getElementById("score").innerText =
            data.score + "/100";

        document.getElementById("content").innerText =
            data.content_quality + "/30";

        document.getElementById("relevance").innerText =
            data.topic_relevance + "/20";

        document.getElementById("organization").innerText =
            data.organization + "/20";

        document.getElementById("grammar").innerText =
            data.grammar + "/15";

        document.getElementById("vocabulary").innerText =
            data.vocabulary + "/15";

        document.getElementById("words").innerText = data.words;
        document.getElementById("sentences").innerText = data.sentences;

        document.getElementById("summary").textContent =
            data.summary;

        document.getElementById("mode").innerText =
            data.evaluation_mode;

        showList("strengths", data.strengths);
        showList("improvements", data.improvements);

        document.getElementById("warning").innerText =
            data.api_warning || "";

        document.getElementById("result").scrollIntoView({
            behavior: "smooth"
        });

        loadHistory();

    } catch (error) {
        alert(error.message);
    } finally {
        btn.disabled = false;
        btn.innerText = "Evaluate with GenAI";
    }
}


function showList(id, items) {

    const list = document.getElementById(id);
    list.innerHTML = "";

    (items || []).forEach(item => {
        const li = document.createElement("li");
        li.textContent = item;
        list.appendChild(li);
    });
}


async function loadHistory() {

    const container = document.getElementById("historyList");

    try {

        const response = await fetch("/history");
        const records = await response.json();

        container.innerHTML = "";

        if (records.length === 0) {
            container.textContent = "No evaluation history available.";
            return;
        }

        records.forEach(record => {

            const item = document.createElement("div");
            item.className = "history-item";

            const details = document.createElement("div");

            const title = document.createElement("strong");
            title.textContent = "Essay #" + record.id;

            const words = document.createElement("p");
            words.textContent = record.word_count + " words";

            const score = document.createElement("strong");
            score.textContent = record.score + "/100";

            details.append(title, words);
            item.append(details, score);

            container.appendChild(item);
        });

    } catch (error) {
        container.textContent = "Unable to load history.";
    }
}


loadHistory();
