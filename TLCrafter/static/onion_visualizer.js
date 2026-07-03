/**
 * onion_visualizer.js
 * 负责处理 OnionSTL 语法树的可视化逻辑
 */

// 初始化 Mermaid 配置
// startOnLoad: false 表示手动控制渲染时机
/* 初始化 Mermaid */
mermaid.initialize({
    startOnLoad: false, // 我们是手动调用的，所以设为 false
    flowchart: {
        useMaxWidth: false, // 【关键】禁用最大宽度限制，允许 SVG 填满容器
        htmlLabels: true,
        curve: 'basis'      // 可选：让连线更圆滑，看起来更高级
    },
    securityLevel: 'loose',
});

/**
 * 读取文本框内容，解析语法树，并调用 Mermaid 进行渲染
 */
function renderTree() {
    const text = document.getElementById("onion_tree_text").value;
    // 获取 prompt 类型
    const promptType = document.getElementById("prompts").value;

    const graphDiv = document.getElementById("mermaid_graph");

    // Loading 动画
    graphDiv.innerHTML = '<div class="text-center mt-5"><div class="spinner-border text-primary" role="status"></div><br>Generating Visualization...</div>';

    fetch("/render_mermaid", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
            tree_text: text,
            prompt_type: promptType
        })
    })
        .then(response => response.json())
        .then(data => {
            if (data.status === "success") {
                // 1. 插入纯文本 Mermaid 代码
                graphDiv.innerHTML = data.mermaid_code;

                // 2. 清除 Mermaid 的处理标记
                graphDiv.removeAttribute("data-processed");

                // 3. 重新渲染
                mermaid.init(undefined, graphDiv).then(() => {
                    // 【额外优化】渲染完成后，检查一下 SVG 是否存在，确保样式生效
                    const svg = graphDiv.querySelector('svg');
                    if (svg) {
                        svg.style.height = "100%";
                        svg.style.width = "100%";
                    }
                });

            } else {
                graphDiv.innerHTML = `<div class="alert alert-danger">Error: ${data.message}</div>`;
            }
        })
        .catch(error => {
            console.error("Error:", error);
            graphDiv.innerHTML = '<div class="alert alert-danger">Network Error</div>';
        });
}