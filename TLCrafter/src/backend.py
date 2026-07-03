import models


def call(args):
    if args.prompt == "stl":  # 仅在生成 stl 时 mock
        case = """
        MetricScope(
            Operator="Global",
            Interval=[0,],
            Child=Relation(
                Operator="Implies",
                Interval=None,
                Left=Relation(
                    Operator="And",
                    Interval=None,
                    Left=Relation(
                        Operator="And",
                        Interval=None,
                        Left=ASP(Com="System", Var="signal_1_n", Rel=">", Formula="1.0"),
                        Right=ASP(Com="System", Var="signal_1_n", Rel="<", Formula="1.2")
                    ),
                    Right=ASP(Com="System", Var="signal_2_n", Rel="==", Formula="signal_3_n")
                ),
                Right=MetricScope(
                    Operator="Future",
                    Interval=[0, 1],
                    Child=MetricScope(
                        Operator="Global",
                        Interval=[0, 47],
                        Child=ASP(Com="System", Var="signal_4_n", Rel="==", Formula="71.4")
                    )
                )
            )
        )
            """
        return (
            (case, 0.5),
            None
        )
    # 2. 统一调用逻辑
    # 无论 args.model 是 "deepseek", "gpt-4" 还是用户自定义的名称
    # 都交由 models.call_model 处理
    try:
        return models.call_model(args)
    except Exception as e:
        print(f"Model Execution Failed: {e}")
        # 返回一个包含错误信息的元组，防止前端崩溃
        return (
            (f"Error: {str(e)}", 0.0),
            None
        )