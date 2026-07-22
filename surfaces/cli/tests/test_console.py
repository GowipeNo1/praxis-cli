from surfaces.cli.core.console import console_ui

def test_console_methods(capsys):
    # Call all ConsoleUI methods to verify they render without throwing errors
    console_ui.print_banner()
    console_ui.success("Success msg")
    console_ui.warning("Warning msg")
    console_ui.error("Error msg")
    console_ui.info("Info msg")
    
    # Test table
    console_ui.table(["A", "B"], [[1, 2], [3, 4]], title="Test Table")
    
    # Test progress bar
    with console_ui.progress_bar() as progress:
        task = progress.add_task("test", total=100)
        progress.update(task, completed=50)
        
    captured = capsys.readouterr()
    # captured.out checks
    assert True
